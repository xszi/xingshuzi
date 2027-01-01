from app import db
from datetime import datetime


class XhsCollectedLink(db.Model):
    """收藏的小红书笔记链接（刷到好笔记时先把链接存下来）。"""
    __tablename__ = 'xhs_collected_links'

    id = db.Column(db.Integer, primary_key=True)
    # 小红书笔记链接
    url = db.Column(db.String(500), nullable=False)
    # 备注：为什么收藏、能借鉴什么
    note = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'url': self.url or '',
            'note': self.note or '',
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None,
        }
