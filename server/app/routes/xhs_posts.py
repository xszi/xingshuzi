import os
import json
import uuid
from datetime import datetime
from pathlib import Path
from flask import Blueprint, jsonify, request, current_app
from werkzeug.utils import secure_filename
from app import db
from app.models.xhs_post import XhsPost, PERIODS, STUDENTS, PRODUCTS, WEEKDAYS
from app.models.xhs_push_queue import XhsPushQueue, STATUS_PENDING, STATUS_PULLED, STATUS_DONE, STATUS_FAILED
from app.utils.auth import admin_required, xhs_submit_auth
from app.utils.uploads import build_upload_url, normalize_upload_url
from app.services.xhs_draft_publisher import XhsError, prepare_images, push_draft
from app.services.xhs_rewrite import (
    DEFAULT_MODELS,
    RewriteError,
    rewrite_content as rewrite_copy,
)

xhs_posts_bp = Blueprint('xhs_posts', __name__)


def _allowed_image(filename):
    if '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in current_app.config['ALLOWED_IMAGE_EXTENSIONS']


def _parse_weekday(value):
    if value in WEEKDAYS:
        return value
    return None


@xhs_posts_bp.route('/upload', methods=['POST'])
@xhs_submit_auth
def upload_image():
    """上传单张配图，返回可访问的图片 URL。"""
    if 'file' not in request.files:
        return jsonify({'code': 400, 'msg': '未找到上传文件'}), 400

    file = request.files['file']
    if not file or file.filename == '':
        return jsonify({'code': 400, 'msg': '文件名为空'}), 400

    if not _allowed_image(file.filename):
        allowed = ', '.join(sorted(current_app.config['ALLOWED_IMAGE_EXTENSIONS']))
        return jsonify({'code': 400, 'msg': f'不支持的图片格式，仅支持: {allowed}'}), 400

    ext = file.filename.rsplit('.', 1)[1].lower()
    filename = f'{uuid.uuid4().hex}.{ext}'

    sub_dir = 'xhs'
    save_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], sub_dir)
    os.makedirs(save_dir, exist_ok=True)
    file.save(os.path.join(save_dir, secure_filename(filename)))

    rel_path = f'{sub_dir}/{filename}'
    base_url = current_app.config.get('PUBLIC_BASE_URL', '')
    url = build_upload_url(base_url, rel_path)

    return jsonify({'code': 200, 'msg': '上传成功', 'data': {'url': url}})


@xhs_posts_bp.route('/rewrite-content', methods=['POST'])
def rewrite_post_content():
    """根据提示词调用百炼 DeepSeek 改写文案，不落库，仅返回结果。"""
    data = request.get_json(silent=True) or {}
    content = (data.get('content') or '').strip()[:1000]
    prompt = (data.get('prompt') or '').strip()[:500]
    if not content:
        return jsonify({'code': 400, 'msg': '请先填写文案'}), 400
    if not prompt:
        return jsonify({'code': 400, 'msg': '请填写二创提示词'}), 400

    model = (current_app.config.get('DASHSCOPE_MODEL') or '').strip()
    try:
        result = rewrite_copy(
            content,
            prompt,
            api_key=current_app.config.get('DASHSCOPE_API_KEY', ''),
            models=(model,) if model else DEFAULT_MODELS,
            base_url=current_app.config.get('DASHSCOPE_BASE_URL'),
        )
    except RewriteError as exc:
        return jsonify({'code': 500, 'msg': str(exc)}), 500
    except Exception as exc:
        current_app.logger.exception('文案二创失败')
        return jsonify({'code': 500, 'msg': f'二创失败：{type(exc).__name__}'}), 500

    return jsonify({'code': 200, 'msg': 'success', 'data': result})


@xhs_posts_bp.route('/<int:post_id>/push-draft', methods=['POST'])
@xhs_submit_auth
def push_post_draft(post_id):
    """推送草稿：本地直接调 Playwright，线上自动入队等待本地客户端拉取。"""
    post = db.session.get(XhsPost, post_id)
    if post is None:
        return jsonify({'code': 404, 'msg': '发布安排不存在'}), 404

    missing = [
        label for label, value in (
            ('标题', post.title),
            ('文案', post.content),
        )
        if not (value or '').strip()
    ]
    if missing:
        return jsonify({'code': 400, 'msg': f'请先补充：{"、".join(missing)}'}), 400

    # 线上无浏览器环境，自动入队，本地客户端拉取执行
    if not current_app.config.get('XHS_PUSH_ENABLED'):
        queue_item = _enqueue(post, request)
        db.session.add(queue_item)
        db.session.commit()
        return jsonify({
            'code': 202,
            'msg': '已入队，等待本地客户端拉取执行（浏览器自动化仅本地可用）',
            'data': {'queue_id': queue_item.id, 'status': queue_item.status}
        }), 202

    # 本地直接调 Playwright
    try:
        work_dir = Path(current_app.config['XHS_PUSH_DIR']) / uuid.uuid4().hex
        post_data = post.to_dict()
        images = prepare_images(
            post_data['images'],
            work_dir,
            Path(current_app.config['UPLOAD_FOLDER']),
        )
        result = push_draft(
            images,
            post.title,
            post.content,
            profile_dir=Path(current_app.config['XHS_PROFILE_DIR']),
            cdp_endpoint=current_app.config['XHS_CDP_ENDPOINT'],
            chrome_bin=current_app.config['XHS_CHROME_BIN'],
        )
        return jsonify({'code': 200, 'msg': result['message'], 'data': result})
    except ValueError as exc:
        return jsonify({'code': 400, 'msg': str(exc)}), 400
    except XhsError as exc:
        return jsonify({'code': 500, 'msg': str(exc)}), 500
    except Exception as exc:
        current_app.logger.exception('推送小红书草稿失败')
        return jsonify({'code': 500, 'msg': f'推送失败：{type(exc).__name__}'}), 500


# ────────────────────── 推送队列管理 ──────────────────────

def _enqueue(post, request) -> XhsPushQueue:
    """把发布安排快照入队，返回新对象（未 commit）。"""
    snapshot = post.to_dict()
    item = XhsPushQueue(
        post_id=post.id,
        title=(snapshot.get('title') or '').strip(),
        content=(snapshot.get('content') or '').strip(),
        images=json.dumps(snapshot.get('images') or [], ensure_ascii=False),
        status=STATUS_PENDING,
        created_by=request.headers.get('X-User', '') or '',
    )
    return item


@xhs_posts_bp.route('/<int:post_id>/enqueue-push', methods=['POST'])
@xhs_submit_auth
def enqueue_push(post_id):
    """显式入队（Web 前端按钮调用；push-draft 在线上自动走这里）。"""
    post = db.session.get(XhsPost, post_id)
    if post is None:
        return jsonify({'code': 404, 'msg': '发布安排不存在'}), 404

    missing = [
        label for label, value in (
            ('标题', post.title),
            ('文案', post.content),
        )
        if not (value or '').strip()
    ]
    if missing:
        return jsonify({'code': 400, 'msg': f'请先补充：{"、".join(missing)}'}), 400

    item = _enqueue(post, request)
    db.session.add(item)
    db.session.commit()
    return jsonify({
        'code': 200,
        'msg': '已入队，本地客户端拉取后执行',
        'data': item.to_dict,
    })


@xhs_posts_bp.route('/push-next', methods=['GET'])
def fetch_next_push():
    """本地客户端拉取下一条 pending 任务，标记为 pulled。"""
    worker = request.headers.get('X-Worker', 'unknown')
    item = (
        XhsPushQueue.query
        .filter_by(status=STATUS_PENDING)
        .order_by(XhsPushQueue.created_at.asc())
        .first()
    )
    if item is None:
        return jsonify({'code': 204, 'msg': '队列为空', 'data': None}), 204

    item.status = STATUS_PULLED
    item.worker = worker
    item.pulled_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'code': 200, 'msg': 'ok', 'data': item.to_dict})


@xhs_posts_bp.route('/push-complete/<int:queue_id>', methods=['POST'])
def complete_push(queue_id):
    """本地客户端汇报执行结果。

    请求体: { "status": "done" | "failed", "message": "..." }
    """
    item = db.session.get(XhsPushQueue, queue_id)
    if item is None:
        return jsonify({'code': 404, 'msg': '任务不存在'}), 404

    body = request.get_json(silent=True) or {}
    status = body.get('status', STATUS_DONE)
    message = (body.get('message') or '').strip() or None

    if status not in (STATUS_DONE, STATUS_FAILED):
        return jsonify({'code': 400, 'msg': f'status 仅支持 {STATUS_DONE}/{STATUS_FAILED}'}), 400

    item.status = status
    item.message = message
    item.done_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'code': 200, 'msg': 'ok', 'data': item.to_dict})


@xhs_posts_bp.route('/push-queue', methods=['GET'])
def list_push_queue():
    """查看队列（支持 status 筛选）。"""
    status_filter = request.args.get('status', '').strip()
    query = XhsPushQueue.query.order_by(XhsPushQueue.created_at.desc())
    if status_filter:
        query = query.filter_by(status=status_filter)
    items = query.limit(100).all()
    return jsonify({
        'code': 200,
        'msg': 'ok',
        'data': [it.to_dict for it in items],
    })


@xhs_posts_bp.route('/push-queue/<int:queue_id>/retry', methods=['POST'])
def retry_push(queue_id):
    """把失败/完成的任务重置回 pending，让本地客户端重新拉。"""
    item = db.session.get(XhsPushQueue, queue_id)
    if item is None:
        return jsonify({'code': 404, 'msg': '任务不存在'}), 404

    item.status = STATUS_PENDING
    item.message = None
    item.worker = None
    item.pulled_at = None
    item.done_at = None
    db.session.commit()
    return jsonify({'code': 200, 'msg': '已重置为待执行', 'data': item.to_dict})


@xhs_posts_bp.route('/push-queue/<int:queue_id>', methods=['DELETE'])
def delete_push_queue(queue_id):
    db.session.delete(db.session.get(XhsPushQueue, queue_id))
    db.session.commit()
    return jsonify({'code': 200, 'msg': '已删除'})


@xhs_posts_bp.route('', methods=['GET'])
def get_posts_by_weekday():
    """获取某个星期全部时段的发布内容。

    查询参数: weekday=mon|tue|...|sun
    """
    weekday = _parse_weekday(request.args.get('weekday', '').strip().lower())
    if not weekday:
        return jsonify({'code': 400, 'msg': f'weekday 无效，需为 {list(WEEKDAYS)} 之一'}), 400

    posts = XhsPost.query.filter_by(weekday=weekday).all()
    return jsonify({
        'code': 200,
        'msg': 'success',
        'data': [post.to_dict() for post in posts]
    })


@xhs_posts_bp.route('/weekdays', methods=['GET'])
def get_marked_weekdays():
    """返回已有发布内容的星期列表（用于打点）。"""
    rows = (
        XhsPost.query
        .with_entities(XhsPost.weekday)
        .distinct()
        .all()
    )
    weekdays = sorted(
        (d[0] for d in rows if d[0] in WEEKDAYS),
        key=lambda w: WEEKDAYS.index(w)
    )
    return jsonify({'code': 200, 'msg': 'success', 'data': {'weekdays': weekdays}})


@xhs_posts_bp.route('/month', methods=['GET'])
def get_marked_days():
    """兼容旧接口：按月查日期已废弃，返回空列表。"""
    return jsonify({'code': 200, 'msg': 'success', 'data': {'dates': []}})


@xhs_posts_bp.route('', methods=['POST'])
@xhs_submit_auth
def save_post():
    """保存某个星期某位同学某时段的发布内容。

    请求体: { weekday, student, period, poster_text, title, images, content, products }
    """
    data = request.get_json() or {}

    weekday = _parse_weekday(str(data.get('weekday', '')).strip().lower())
    if not weekday:
        return jsonify({'code': 400, 'msg': f'weekday 无效，需为 {list(WEEKDAYS)} 之一'}), 400

    student = data.get('student', 'a')
    if student not in STUDENTS:
        return jsonify({'code': 400, 'msg': f'student 无效，需为 {list(STUDENTS)} 之一'}), 400

    period = data.get('period')
    if period not in PERIODS:
        return jsonify({'code': 400, 'msg': f'period 无效，需为 {list(PERIODS)} 之一'}), 400

    images = data.get('images', [])
    if not isinstance(images, list):
        images = [images] if images else []
    base_url = current_app.config.get('PUBLIC_BASE_URL', '')
    images = [normalize_upload_url(u, base_url) for u in images]
    images_json = json.dumps(images, ensure_ascii=False)

    products = data.get('products', [])
    if not isinstance(products, list):
        products = [products] if products else []
    products = [p for p in PRODUCTS if p in products]
    raw_products = data.get('products', [])
    if isinstance(raw_products, list) and raw_products:
        invalid = [p for p in raw_products if p not in PRODUCTS]
        if invalid:
            return jsonify({'code': 400, 'msg': f'所挂商品包含无效项: {invalid}'}), 400
    products_json = json.dumps(products, ensure_ascii=False)

    post = XhsPost.query.filter_by(
        weekday=weekday, student=student, period=period
    ).first()
    if post is None:
        post = XhsPost(weekday=weekday, student=student, period=period)
        db.session.add(post)

    post.poster_text = (data.get('poster_text') or '').strip()
    post.title = (data.get('title') or '').strip()
    post.images = images_json
    post.content = (data.get('content') or '').strip()
    post.product = products_json
    post.is_hot = bool(data.get('is_hot', False))

    db.session.commit()

    return jsonify({
        'code': 200,
        'msg': '保存成功',
        'data': post.to_dict()
    })


@xhs_posts_bp.route('/<int:post_id>', methods=['DELETE'])
@admin_required
def delete_post(post_id):
    """删除某条发布内容"""
    post = XhsPost.query.get(post_id)
    if not post:
        return jsonify({'code': 404, 'msg': '内容不存在'}), 404

    db.session.delete(post)
    db.session.commit()
    return jsonify({'code': 200, 'msg': '删除成功'})


@xhs_posts_bp.route('/submit-password', methods=['PUT'])
@admin_required
def change_submit_password():
    """修改小红书提交密码（仅管理员）。"""
    from app.utils.app_settings import set_xhs_submit_password

    data = request.get_json() or {}
    new_password = (data.get('new_password') or '').strip()

    if len(new_password) < 4:
        return jsonify({'code': 400, 'msg': '新提交密码至少 4 位'}), 400

    set_xhs_submit_password(new_password)
    return jsonify({'code': 200, 'msg': '提交密码已更新'})
