"""推送草稿任务队列表——线上 Web 入队，本地客户端拉取执行。"""
from datetime import datetime
from app import db


# 状态枚举
STATUS_PENDING = 'pending'       # 待拉取
STATUS_PULLED = 'pulled'         # 本地客户端已领取，执行中
STATUS_DONE = 'done'             # 成功填到编辑器（人工手动存草稿）
STATUS_FAILED = 'failed'         # 执行失败，message 里有原因
STATUS_EXPIRED = 'expired'       # 超时未处理（例如 6 小时）

STATUSES = (STATUS_PENDING, STATUS_PULLED, STATUS_DONE, STATUS_FAILED, STATUS_EXPIRED)


class XhsPushQueue(db.Model):
    __tablename__ = 'xhs_push_queue'

    id = db.Column(db.Integer, primary_key=True)
    # 关联的发布安排
    post_id = db.Column(db.Integer, nullable=False, index=True)

    # 冗余快照：入队时拷贝发布安排当前值，避免后续编辑导致推送内容漂移
    title = db.Column(db.String(100), nullable=False, default='')
    content = db.Column(db.Text, nullable=False, default='')
    images = db.Column(db.Text, nullable=False, default='[]')  # JSON 数组

    # 队列状态
    status = db.Column(db.String(16), nullable=False, default=STATUS_PENDING, index=True)
    message = db.Column(db.Text, nullable=True)                 # 失败原因 / 成功提示

    # 客户端执行信息
    worker = db.Column(db.String(64), nullable=True)            # 客户端标识（机器名等）
    pulled_at = db.Column(db.DateTime, nullable=True)
    done_at = db.Column(db.DateTime, nullable=True)

    # 入队元信息
    created_by = db.Column(db.String(64), nullable=True)        # 入队的用户名
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    @property
    def pending(self) -> bool:
        return self.status == STATUS_PENDING

    @property
    def to_dict(self) -> dict:
        """返回给本地客户端的字段（含快照内容）。"""
        import json
        try:
            images = json.loads(self.images) if self.images else []
        except Exception:
            images = []
        return {
            'id': self.id,
            'post_id': self.post_id,
            'title': self.title,
            'content': self.content,
            'images': images,
            'status': self.status,
            'message': self.message,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
