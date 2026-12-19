"""SQLite log of every scan's comp estimate, so you can see price trends and spot a softening market."""
import sqlite3
import time


class History:
    def __init__(self, path="flipfinder_history.db"):
        self.db = sqlite3.connect(path)
        self.db.execute("create table if not exists est(ts real, query text, resale real, n int)")
        self.db.execute("create table if not exists deals(ts real, query text, source text, title text, "
                        "url text, cost real, resale real, profit real)")

    def record_estimate(self, query, resale, n):
        self.db.execute("insert into est values(?,?,?,?)", (time.time(), query, resale, n))
        self.db.commit()

    def median_30d(self, query):
        import statistics
        rows = self.db.execute("select resale from est where query=? and ts>?",
                               (query, time.time() - 30 * 86400)).fetchall()
        return statistics.median(r[0] for r in rows) if len(rows) >= 3 else None

    def record_deals(self, query, deals):
        self.db.executemany(
            "insert into deals values(?,?,?,?,?,?,?,?)",
            [(time.time(), query, d.listing.source, d.listing.title, d.listing.url,
              d.listing.total, d.resale_price, d.profit) for d in deals])
        self.db.commit()
