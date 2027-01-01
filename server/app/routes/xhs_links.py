import re
from flask import Blueprint, jsonify, request
from app import db
from app.models.xhs_link import XhsCollectedLink
from app.utils.auth import xhs_submit_auth

xhs_links_bp = Blueprint('xhs_links', __name__)

# 只接受 http(s) 链接，避免 javascript: 之类的伪协议
_URL_RE = re.compile(r'^https?://\S+$', re.IGNORECASE)

# 从小红书分享文案里把链接抠出来（分享时通常带一大段文字）
_SHARE_URL_RE = re.compile(r'https?://[^\s，,、）)】\]]+')


def _extract_url(raw):
    """支持直接粘贴链接，或粘贴「整段分享文案」。"""
    raw = (raw or '').strip()
    if not raw:
        return ''
    if _URL_RE.match(raw):
        return raw
    hit = _SHARE_URL_RE.search(raw)
    return hit.group(0) if hit else ''


@xhs_links_bp.route('', methods=['GET'])
def list_links():
    """收藏链接列表，按收藏时间倒序。"""
    links = XhsCollectedLink.query.order_by(
        XhsCollectedLink.created_at.desc(), XhsCollectedLink.id.desc()
    ).all()
    return jsonify({'code': 200, 'msg': 'success', 'data': [l.to_dict() for l in links]})


@xhs_links_bp.route('', methods=['POST'])
@xhs_submit_auth
def create_link():
    """新增收藏链接。

    请求体: { url, note }
    """
    data = request.get_json() or {}
    url = _extract_url(data.get('url'))
    if not url:
        return jsonify({'code': 400, 'msg': '请粘贴有效的小红书链接（需以 http/https 开头）'}), 400
    if len(url) > 500:
        return jsonify({'code': 400, 'msg': '链接过长'}), 400

    existed = XhsCollectedLink.query.filter_by(url=url).first()
    if existed:
        return jsonify({'code': 400, 'msg': '这个链接已经收藏过了'}), 400

    link = XhsCollectedLink(url=url, note=(data.get('note') or '').strip()[:500])
    db.session.add(link)
    db.session.commit()

    return jsonify({'code': 200, 'msg': '已收藏', 'data': link.to_dict()})


@xhs_links_bp.route('/<int:link_id>/delete', methods=['POST'])
@xhs_submit_auth
def delete_link(link_id):
    """删除收藏链接。"""
    link = db.session.get(XhsCollectedLink, link_id)
    if link is None:
        return jsonify({'code': 404, 'msg': '链接不存在'}), 404

    db.session.delete(link)
    db.session.commit()
    return jsonify({'code': 200, 'msg': '已删除'})
