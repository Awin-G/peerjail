from peewee import SqliteDatabase

# 创建SQLite数据库连接
db = SqliteDatabase('peerjail.db')

# 数据库初始化函数
def init_db():
    db.connect()
    # 导入所有模型
    from .models import Peer, BanRecord, PeerStatus
    # 创建表
    db.create_tables([Peer, BanRecord, PeerStatus])
    print("数据库初始化完成")

# 数据库关闭函数
def close_db():
    if not db.is_closed():
        db.close()
        print("数据库连接已关闭")
