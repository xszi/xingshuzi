import os
import json
import uuid
from datetime import datetime
from pathlib import Path
from flask import Blueprint, jsonify, request, current_app
from werkzeug.utils import secure_filename
from app import db
from app.models.xhs_post import XhsPost, PERIODS, STUDENTS, PRODUCTS, WEEKDAYS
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
    """推送草稿：直接在服务端本机用 Playwright 调起浏览器。

    仅本地开发环境可用（XHS_PUSH_ENABLED=true + 有 Chromium + 有带调试端口的 Chrome profile）。
    线上容器默认关闭：docker-compose 显式设 XHS_PUSH_ENABLED=false。
    """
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

    if not current_app.config.get('XHS_PUSH_ENABLED'):
        return jsonify({
            'code': 503,
            'msg': '推送草稿仅本地开发可用——它需要在本机跑 Playwright 接管 Chrome。请在本地用 python run.py 启动服务，或在 docker-compose 显式设 XHS_PUSH_ENABLED=true（容器内还要有 Chromium + 有头显示环境）。'
        }), 503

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


@xhs_posts_bp.route('', methods=['GET'])
def get_posts_by_weekday():
    """获取发布内容。

    查询参数: weekday=mon|tue|...|sun（缺省或 all 时返回全部）
    """
    raw = request.args.get('weekday', '').strip().lower()
    if raw in ('', 'all'):
        posts = XhsPost.query.all()
    else:
        weekday = _parse_weekday(raw)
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
    """返回已有发布内容的星期列表（按创建日期计算，用于打点）。"""
    rows = (
        XhsPost.query
        .with_entities(XhsPost.created_at)
        .all()
    )
    weekday_names = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
    weekdays = sorted({
        weekday_names[row[0].weekday()]
        for row in rows
        if row[0] is not None
    })
    weekdays = sorted(weekdays, key=lambda w: WEEKDAYS.index(w))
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
    is_new = post is None
    if post is None:
        post = XhsPost(weekday=weekday, student=student, period=period)
        db.session.add(post)

    # 记录修改前的内容字段，用于判断这次是不是一次真正的「提交」
    prev_content = (post.poster_text, post.title, post.images, post.content)

    post.poster_text = (data.get('poster_text') or '').strip()
    post.title = (data.get('title') or '').strip()
    post.images = images_json
    post.content = (data.get('content') or '').strip()

    # 提交时间：新建、来自「添加发布安排」页、或内容确有变化时刷新；
    # 只改上线链接/互动数据不刷新，保证时间轴排序反映内容提交时间
    content_changed = prev_content != (post.poster_text, post.title, post.images, post.content)
    if is_new or data.get('from_schedule') or content_changed:
        post.submitted_at = datetime.utcnow()

    # 上线链接为选填，未传该字段时保持原值（避免其它入口更新时被清空）
    if 'online_url' in data:
        post.online_url = (data.get('online_url') or '').strip() or None

    # 互动数据为选填，未传时保持原值
    for metric in ('views', 'likes', 'comments'):
        if metric in data:
            try:
                setattr(post, metric, max(0, int(data.get(metric) or 0)))
            except (TypeError, ValueError):
                setattr(post, metric, 0)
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


@xhs_posts_bp.route('/<int:post_id>/delete', methods=['POST'])
@xhs_submit_auth
def delete_post_with_password(post_id):
    """删除某条发布内容（提交密码校验，供免登录的查看页使用）。"""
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
