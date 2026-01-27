from peewee import Model, CharField, IntegerField, FloatField, DateTimeField, BooleanField, ForeignKeyField
from .database import db
from datetime import datetime

class BaseModel(Model):
    class Meta:
        database = db

class TextField(CharField):
    """文本字段，用于存储较长的文本"""
    def __init__(self, *args, **kwargs):
        kwargs['max_length'] = 10000  # 设置较大的长度限制
        super().__init__(*args, **kwargs)

class Peer(BaseModel):
    """Peer信息模型"""
    ip = CharField(max_length=45, index=True)  # IPv4或IPv6地址
    port = IntegerField(index=True)  # 端口号
    peer_id = CharField(max_length=60, index=True)  # Peer ID
    client = CharField(max_length=100, null=True)  # 客户端标识

    first_seen = DateTimeField(default=datetime.now)  # 首次出现时间
    last_seen = DateTimeField(default=datetime.now)  # 最后出现时间
    
    class Meta:
        indexes = (
            (('ip', 'port', 'peer_id'), True),  # IP和端口的组合唯一索引
        )

class PeerStatus(BaseModel):
    """Peer状态模型"""
    peer = ForeignKeyField(Peer, backref='status_records')  # 关联的Peer
    upload_amount = FloatField(default=0)  # 上传量（字节）
    download_amount = FloatField(default=0)  # 下载量（字节）
    progress = FloatField(default=0.0)  # 进度（0-1）
    file_relevance = FloatField(default=0.0)  # 文件关联度（0-1）
    ideal_progress = FloatField(default=0.0)  # 理想进度（0-1）
    seen_at = DateTimeField(default=datetime.now)  # 最后出现时间

class BanRecord(BaseModel):
    """封禁记录模型"""
    peer = ForeignKeyField(Peer, backref='ban_records')  # 关联的Peer
    ban_level = IntegerField(default=1)  # 封禁等级：轻度1、中度2、重度3、永久4
    ban_reason = TextField()  # 封禁原因
    ban_duration = IntegerField()  # 封禁时长（秒，-1表示永久）
    ban_time = DateTimeField(default=datetime.now)  # 封禁时间
    unban_time = DateTimeField(null=True)  # 解封时间
    is_active = BooleanField(default=True)  # 是否有效
    
    class Meta:
        pass
