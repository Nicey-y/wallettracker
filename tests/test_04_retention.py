import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from database import add_entry, set_budget, delete_old_entries


# pytest tests/test_03_scheduler.py -v

async def count_entries(db) -> int:
    async with db.execute("SELECT COUNT(*) FROM entries") as cursor:
        row = await cursor.fetchone()
        return row[0]


async def age_entry(db, entry_id: int, days: int):
    """Backdates an entry's timestamp so we can simulate old data."""
    await db.execute(
        "UPDATE entries SET timestamp = datetime('now', ?) WHERE id = ?",
        (f"-{days} days", entry_id)
    )
    await db.commit()


class TestDeleteOldEntries:

    async def test_deletes_old_keeps_recent(self, db):
        await add_entry(user_id='user1', amount=10.0, category='Grocery', conn=db)  # id 1
        await add_entry(user_id='user1', amount=20.0, category='Snack', conn=db)    # id 2
        await age_entry(db, 1, 61)  # older than 60 days

        deleted = await delete_old_entries(60, conn=db)

        assert deleted == 1
        assert await count_entries(db) == 1
        async with db.execute("SELECT id FROM entries") as cursor:
            remaining = await cursor.fetchall()
        assert remaining[0][0] == 2  # the recent one survived

    async def test_entry_just_inside_window_is_kept(self, db):
        await add_entry(user_id='user1', amount=10.0, category='Grocery', conn=db)
        await age_entry(db, 1, 59)

        deleted = await delete_old_entries(60, conn=db)

        assert deleted == 0
        assert await count_entries(db) == 1

    async def test_nothing_to_delete_returns_zero(self, db):
        await add_entry(user_id='user1', amount=10.0, category='Grocery', conn=db)

        assert await delete_old_entries(60, conn=db) == 0
        assert await count_entries(db) == 1

    async def test_empty_table_returns_zero(self, db):
        assert await delete_old_entries(60, conn=db) == 0

    async def test_deletes_old_entries_across_all_users(self, db):
        await add_entry(user_id='user1', amount=10.0, category='Grocery', conn=db)
        await add_entry(user_id='user2', amount=15.0, category='Snack', conn=db)
        await age_entry(db, 1, 90)
        await age_entry(db, 2, 90)

        assert await delete_old_entries(60, conn=db) == 2
        assert await count_entries(db) == 0

    async def test_custom_days_parameter(self, db):
        await add_entry(user_id='user1', amount=10.0, category='Grocery', conn=db)
        await age_entry(db, 1, 10)

        assert await delete_old_entries(30, conn=db) == 0  # 10 days old, 30-day window
        assert await delete_old_entries(7, conn=db) == 1   # 10 days old, 7-day window

    async def test_budgets_are_untouched(self, db):
        await set_budget(user_id='user1', amount=500.0, period='monthly', conn=db)
        await add_entry(user_id='user1', amount=10.0, category='Grocery', conn=db)
        await age_entry(db, 1, 90)

        await delete_old_entries(60, conn=db)

        async with db.execute("SELECT COUNT(*) FROM budgets") as cursor:
            assert (await cursor.fetchone())[0] == 1