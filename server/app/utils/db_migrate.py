"""数据库表结构幂等迁移（部署新代码后自动补齐缺失字段）。"""

from sqlalchemy import inspect, text


def _index_exists(inspector, table, index_name):
    return any(
        idx['name'] == index_name
        for idx in inspector.get_indexes(table)
    )


def ensure_xhs_posts_schema(db):
    """补齐 xhs_posts 缺失列，并迁移为按星期维度存储。"""
    try:
        inspector = inspect(db.engine)
        if 'xhs_posts' not in inspector.get_table_names():
            return

        columns = {c['name'] for c in inspector.get_columns('xhs_posts')}

        if 'student' not in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts "
                "ADD COLUMN student varchar(10) NOT NULL DEFAULT 'a' "
                "COMMENT '账号: a/b/c/d' AFTER post_date"
            ))
            db.session.commit()
            print('[migrate] Added column xhs_posts.student')
            columns.add('student')

        if 'poster_text' not in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts "
                "ADD COLUMN poster_text varchar(200) DEFAULT NULL "
                "COMMENT '大字报文字' AFTER period"
            ))
            db.session.commit()
            print('[migrate] Added column xhs_posts.poster_text')
            columns.add('poster_text')

        if 'online_url' not in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts "
                "ADD COLUMN online_url varchar(500) DEFAULT NULL "
                "COMMENT '上线链接（选填）' AFTER content"
            ))
            db.session.commit()
            print('[migrate] Added column xhs_posts.online_url')
            columns.add('online_url')

        if 'submitted_at' not in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts "
                "ADD COLUMN submitted_at datetime DEFAULT NULL "
                "COMMENT '内容提交到本项目的时间（UTC）' AFTER created_at"
            ))
            db.session.commit()
            print('[migrate] Added column xhs_posts.submitted_at')
            columns.add('submitted_at')
            # 历史数据没有提交时间，用最后一次更新时间近似回填
            db.session.execute(text(
                "UPDATE xhs_posts SET submitted_at = COALESCE(updated_at, created_at) "
                "WHERE submitted_at IS NULL"
            ))
            db.session.commit()
            print('[migrate] Backfilled xhs_posts.submitted_at from updated_at')

        if 'is_published' not in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts "
                "ADD COLUMN is_published tinyint(1) NOT NULL DEFAULT 0 "
                "COMMENT '发布状态：1 已发布 / 0 未发布' AFTER online_url"
            ))
            db.session.commit()
            print('[migrate] Added column xhs_posts.is_published')
            columns.add('is_published')
            # 历史数据沿用原规则：填了上线链接即视为已发布
            db.session.execute(text(
                "UPDATE xhs_posts SET is_published = 1 "
                "WHERE online_url IS NOT NULL AND online_url <> ''"
            ))
            db.session.commit()
            print('[migrate] Backfilled xhs_posts.is_published from online_url')

        if 'is_unclassified' not in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts "
                "ADD COLUMN is_unclassified tinyint(1) NOT NULL DEFAULT 0 "
                "COMMENT '待分类：1 待人工指定号别与周几' AFTER id"
            ))
            db.session.commit()
            print('[migrate] Added column xhs_posts.is_unclassified')
            columns.add('is_unclassified')

        for metric in ('views', 'likes', 'comments'):
            if metric not in columns:
                db.session.execute(text(
                    f"ALTER TABLE xhs_posts "
                    f"ADD COLUMN {metric} int NOT NULL DEFAULT 0 "
                    f"COMMENT '互动数据（选填）'"
                ))
                db.session.commit()
                print(f'[migrate] Added column xhs_posts.{metric}')
                columns.add(metric)

        if 'weekday' not in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts "
                "ADD COLUMN weekday varchar(10) DEFAULT NULL "
                "COMMENT '星期: mon~sun' AFTER id"
            ))
            db.session.commit()
            print('[migrate] Added column xhs_posts.weekday')
            columns.add('weekday')

        if 'weekday' in columns and 'post_date' in columns:
            db.session.execute(text("""
                UPDATE xhs_posts SET weekday = CASE DAYOFWEEK(post_date)
                    WHEN 2 THEN 'mon' WHEN 3 THEN 'tue' WHEN 4 THEN 'wed'
                    WHEN 5 THEN 'thu' WHEN 6 THEN 'fri' WHEN 7 THEN 'sat'
                    WHEN 1 THEN 'sun'
                END
                WHERE weekday IS NULL AND post_date IS NOT NULL
            """))
            db.session.commit()
            print('[migrate] Backfilled xhs_posts.weekday from post_date')

            db.session.execute(text("""
                DELETE t1 FROM xhs_posts t1
                INNER JOIN xhs_posts t2
                  ON t1.weekday = t2.weekday
                 AND t1.student = t2.student
                 AND t1.period = t2.period
                 AND t1.id < t2.id
            """))
            db.session.commit()
            print('[migrate] Deduped xhs_posts by weekday/student/period')

        # 待分类笔记允许三个维度为空，因此三个字段都要放开 NOT NULL
        if 'weekday' in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts MODIFY COLUMN weekday varchar(10) NULL "
                "COMMENT '星期: mon~sun，待分类时为空'"
            ))
            db.session.commit()

        if 'student' in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts MODIFY COLUMN student varchar(10) NULL "
                "COMMENT '账号: a/b/c/d/e/g/h，待分类时为空'"
            ))
            db.session.commit()

        if 'period' in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts MODIFY COLUMN period varchar(20) NULL "
                "COMMENT '时段，待分类时为空'"
            ))
            db.session.commit()

        if 'post_date' in columns:
            db.session.execute(text(
                "ALTER TABLE xhs_posts MODIFY COLUMN post_date date NULL "
                "COMMENT '遗留字段，不再作为业务维度'"
            ))
            db.session.commit()
            print('[migrate] Made xhs_posts.post_date nullable')

        inspector = inspect(db.engine)

        if _index_exists(inspector, 'xhs_posts', 'uq_date_student_period'):
            db.session.execute(text(
                "ALTER TABLE xhs_posts DROP INDEX uq_date_student_period"
            ))
            db.session.commit()
            print('[migrate] Dropped old index uq_date_student_period')

        # 同一「周几 + 号别 + 时段」不再限制只能有一条：新流程下笔记是流水记录，
        # 人工归类时允许同槽位存在多条
        inspector = inspect(db.engine)
        if _index_exists(inspector, 'xhs_posts', 'uq_weekday_student_period'):
            db.session.execute(text(
                "ALTER TABLE xhs_posts DROP INDEX uq_weekday_student_period"
            ))
            db.session.commit()
            print('[migrate] Dropped index uq_weekday_student_period')

    except Exception as e:
        db.session.rollback()
        print(f'[migrate] xhs_posts schema check failed: {e}')


def ensure_xhs_links_schema(db):
    """确保收藏链接表存在。"""
    try:
        from app.models.xhs_link import XhsCollectedLink  # noqa: F401
        inspector = inspect(db.engine)
        if 'xhs_collected_links' not in inspector.get_table_names():
            db.create_all()
            print('[migrate] Created table xhs_collected_links')
    except Exception as e:
        db.session.rollback()
        print(f'[migrate] xhs_collected_links check failed: {e}')


def ensure_app_settings_schema(db):
    """确保 app_settings 表存在并写入默认提交密码。"""
    try:
        from app.utils.app_settings import ensure_default_xhs_submit_password
        inspector = inspect(db.engine)
        if 'app_settings' not in inspector.get_table_names():
            db.create_all()
        ensure_default_xhs_submit_password()
    except Exception as e:
        db.session.rollback()
        print(f'[migrate] app_settings check failed: {e}')


def ensure_xhs_push_queue_schema(db):
    """确保推送草稿队列表存在。"""
    try:
        from app.models.xhs_push_queue import XhsPushQueue  # noqa: F401
        inspector = inspect(db.engine)
        if 'xhs_push_queue' not in inspector.get_table_names():
            db.create_all()
            print('[migrate] Created table xhs_push_queue')
    except Exception as e:
        db.session.rollback()
        print(f'[migrate] xhs_push_queue check failed: {e}')
