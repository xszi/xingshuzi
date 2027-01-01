from app import db
from datetime import datetime
from config.config import Config
from app.utils.uploads import normalize_upload_url

# 星期枚举：周一 ~ 周日（循环发布模板，无具体日期）
WEEKDAYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')

# 时段枚举：早 / 中 / 初晚 / 中晚 / 深晚
# 注：evening/night 为历史枚举值，仅显示名调整为「初晚 / 中晚」，值保持不变
PERIODS = ('morning', 'noon', 'evening', 'night', 'late_night')

# 同学枚举：
#   a 考研爽文故事 / b 四六级 / c 考公行测 / d 测试天赋 / e 考研思维导词 / g 考公申论 / h 测试城市
STUDENTS = ('a', 'b', 'c', 'd', 'e', 'g', 'h')

# 所挂商品可选项（多选，可为空）
PRODUCTS = ('考研', '雅思', '六级', '四级', '小学语法学习纸')


class XhsPost(db.Model):
    """小红书笔记：新入库的笔记先进入「待分类」（三个维度为空），

    之后由人工指定 号别 + 周几，时段按提交时间自动推断。
    """
    __tablename__ = 'xhs_posts'

    id = db.Column(db.Integer, primary_key=True)
    # 待分类标记：为 1 时 weekday/student/period 均为空，等待人工归类
    is_unclassified = db.Column(db.Boolean, nullable=False, default=False, index=True)
    # 星期：mon(周一) ~ sun(周日)，待分类时为空
    weekday = db.Column(db.String(10), nullable=True)
    # 遗留字段，不再作为业务维度
    post_date = db.Column(db.Date, nullable=True)
    # 账号：a / b / c / d / e / g / h，待分类时为空
    student = db.Column(db.String(10), nullable=True)
    # 时段：morning / noon / evening / night / late_night，待分类时为空
    period = db.Column(db.String(20), nullable=True)
    # 大字报文字（配图上的醒目短句）
    poster_text = db.Column(db.String(200))
    # 标题
    title = db.Column(db.String(200))
    # 配图：多张图片地址，存为 JSON 数组字符串
    images = db.Column(db.Text)
    # 文案
    content = db.Column(db.Text)
    # 上线链接（发布后的笔记地址，选填）
    online_url = db.Column(db.String(500))
    # 发布状态：由编辑时的开关直接控制（不再依赖是否填写上线链接）
    is_published = db.Column(db.Boolean, nullable=False, default=False)
    # 互动数据（选填，手动维护）
    views = db.Column(db.Integer, nullable=False, default=0)
    likes = db.Column(db.Integer, nullable=False, default=0)
    comments = db.Column(db.Integer, nullable=False, default=0)
    # 所挂商品：可多选，存为 JSON 数组字符串
    product = db.Column(db.Text)
    # 是否爆文
    is_hot = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    # 内容提交到本项目的时间（UTC）：新建或内容有变更时刷新，仅改互动数据不刷新
    submitted_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        import json
        try:
            images = json.loads(self.images) if self.images else []
        except (ValueError, TypeError):
            images = []

        # 所挂商品现为多选，存为 JSON 数组；兼容旧的纯文本单值
        products = []
        if self.product:
            try:
                parsed = json.loads(self.product)
                products = parsed if isinstance(parsed, list) else [parsed]
            except (ValueError, TypeError):
                products = [self.product]

        return {
            'id': self.id,
            'is_unclassified': bool(self.is_unclassified),
            'weekday': self.weekday or '',
            'post_date': self.post_date.strftime('%Y-%m-%d') if self.post_date else None,
            'student': self.student or '',
            'period': self.period or '',
            'poster_text': self.poster_text or '',
            'title': self.title or '',
            'images': [
                normalize_upload_url(u, Config.PUBLIC_BASE_URL) for u in images
            ],
            'content': self.content or '',
            'online_url': self.online_url or '',
            'is_published': bool(self.is_published),
            'views': int(self.views or 0),
            'likes': int(self.likes or 0),
            'comments': int(self.comments or 0),
            'products': products,
            'is_hot': bool(self.is_hot),
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None,
            'submitted_at': self.submitted_at.strftime('%Y-%m-%d %H:%M:%S') if self.submitted_at else None
        }
