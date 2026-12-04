# -*- coding: utf-8 -*-
import sqlite3
import threading
import time

import config

_lock = threading.RLock()
DAY = 86400


def _conn():
    c = sqlite3.connect(config.DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def q(sql, args=(), one=False, all_=False, commit=False):
    with _lock:
        c = _conn()
        try:
            cur = c.execute(sql, args)
            res = None
            if one:
                row = cur.fetchone()
                res = dict(row) if row else None
            elif all_:
                res = [dict(r) for r in cur.fetchall()]
            else:
                res = cur.rowcount
            if commit:
                c.commit()
            return res
        finally:
            c.close()


def init():
    with _lock:
        c = _conn()
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, joined_at INTEGER,
            trial_used INTEGER DEFAULT 0, key TEXT, expires_at INTEGER DEFAULT 0,
            ref_by INTEGER, ref_rewarded INTEGER DEFAULT 0, banned INTEGER DEFAULT 0,
            notified_soon INTEGER DEFAULT 0, notified_exp INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS payments(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, plan_id TEXT, method TEXT,
            amount REAL, currency TEXT, status TEXT DEFAULT 'pending', created INTEGER,
            ext_id TEXT, proof TEXT);
        CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS state(user_id INTEGER PRIMARY KEY, v TEXT);
        """)
        c.commit()
        c.close()


now = lambda: int(time.time())


# ── users ──
def get_user(uid):
    return q("SELECT * FROM users WHERE id=?", (uid,), one=True)


def touch_user(uid, username, first_name, ref_by=None):
    """Создаёт пользователя; возвращает (user, is_new)."""
    u = get_user(uid)
    if u:
        q("UPDATE users SET username=?, first_name=? WHERE id=?", (username, first_name, uid), commit=True)
        return get_user(uid), False
    if ref_by == uid or (ref_by and not get_user(ref_by)):
        ref_by = None
    q("INSERT INTO users(id,username,first_name,joined_at,ref_by) VALUES(?,?,?,?,?)",
      (uid, username, first_name, now(), ref_by), commit=True)
    return get_user(uid), True


def is_active(u):
    return bool(u and u["expires_at"] > now())


def trial_available(u):
    import config as c
    return c.TRIAL_ENABLED and not u["trial_used"] and not is_active(u)


def claim_trial(uid):
    """Атомарно занимает пробный период: True только один раз."""
    return q("UPDATE users SET trial_used=1 WHERE id=? AND trial_used=0 AND expires_at<=?",
             (uid, now()), commit=True) == 1


def pick_key(uid):
    """Возвращает ключ пользователя; при первой выдаче берёт наименее загруженный из пула."""
    import config as c
    u = get_user(uid)
    pool = [k for k in c.SUBSCRIPTION_KEYS if k]
    if not pool:
        return None
    if u and u["key"] in pool:
        return u["key"]
    counts = {k: 0 for k in pool}
    for r in q("SELECT key, COUNT(*) n FROM users WHERE key IS NOT NULL GROUP BY key", all_=True):
        if r["key"] in counts:
            counts[r["key"]] = r["n"]
    key = min(pool, key=lambda k: counts[k])
    q("UPDATE users SET key=? WHERE id=?", (key, uid), commit=True)
    return key


def extend(uid, days, trial=False):
    """Продлевает подписку на days дней от большего из (сейчас, конец текущей). Возвращает новую дату."""
    u = get_user(uid)
    base = max(now(), u["expires_at"] or 0)
    exp = base + int(days * DAY)
    q("UPDATE users SET expires_at=?, notified_soon=0, notified_exp=0, trial_used=trial_used OR ? WHERE id=?",
      (exp, 1 if trial else 0, uid), commit=True)
    pick_key(uid)
    return exp


def revoke(uid):
    q("UPDATE users SET expires_at=?, notified_soon=1, notified_exp=1 WHERE id=?", (now(), uid), commit=True)


def referrals_count(uid):
    return q("SELECT COUNT(*) n FROM users WHERE ref_by=?", (uid,), one=True)["n"]


def referrals_paid(uid):
    return q("SELECT COUNT(*) n FROM users WHERE ref_by=? AND ref_rewarded=1", (uid,), one=True)["n"]


def all_user_ids():
    return [r["id"] for r in q("SELECT id FROM users WHERE banned=0", all_=True)]


# ── payments ──
def new_payment(uid, plan_id, method, amount, currency, ext_id=None):
    with _lock:
        c = _conn()
        cur = c.execute("INSERT INTO payments(user_id,plan_id,method,amount,currency,created,ext_id) VALUES(?,?,?,?,?,?,?)",
                        (uid, plan_id, method, amount, currency, now(), ext_id))
        c.commit()
        pid = cur.lastrowid
        c.close()
        return pid


def get_payment(pid):
    return q("SELECT * FROM payments WHERE id=?", (pid,), one=True)


def set_payment(pid, **fields):
    keys = ", ".join(f"{k}=?" for k in fields)
    q(f"UPDATE payments SET {keys} WHERE id=?", (*fields.values(), pid), commit=True)


def mark_paid(pid):
    """Атомарно: True только при первом переводе pending -> paid (защита от двойной выдачи)."""
    return q("UPDATE payments SET status='paid' WHERE id=? AND status IN ('pending','review')", (pid,), commit=True) == 1


def pending_crypto(uid):
    return q("SELECT * FROM payments WHERE user_id=? AND method='crypto' AND status='pending' ORDER BY id DESC",
             (uid,), all_=True)


def first_paid(uid):
    return q("SELECT COUNT(*) n FROM payments WHERE user_id=? AND status='paid'", (uid,), one=True)["n"]


# ── kv / state ──
def kv_get(k):
    r = q("SELECT v FROM kv WHERE k=?", (k,), one=True)
    return r["v"] if r else None


def kv_set(k, v):
    q("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v), commit=True)


def state_get(uid):
    r = q("SELECT v FROM state WHERE user_id=?", (uid,), one=True)
    return r["v"] if r else None


def state_set(uid, v):
    if v is None:
        q("DELETE FROM state WHERE user_id=?", (uid,), commit=True)
    else:
        q("INSERT INTO state(user_id,v) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET v=excluded.v", (uid, v), commit=True)


# ── stats ──
def stats():
    t = now()
    return {
        "users": q("SELECT COUNT(*) n FROM users", one=True)["n"],
        "active": q("SELECT COUNT(*) n FROM users WHERE expires_at>?", (t,), one=True)["n"],
        "trial": q("SELECT COUNT(*) n FROM users WHERE trial_used=1", one=True)["n"],
        "paid": q("SELECT COUNT(*) n FROM payments WHERE status='paid'", one=True)["n"],
        "today": q("SELECT COUNT(*) n FROM users WHERE joined_at>?", (t - DAY,), one=True)["n"],
        "rub": q("SELECT COALESCE(SUM(amount),0) s FROM payments WHERE status='paid' AND currency='RUB'", one=True)["s"],
        "stars": q("SELECT COALESCE(SUM(amount),0) s FROM payments WHERE status='paid' AND currency='XTR'", one=True)["s"],
        "usdt": q("SELECT COALESCE(SUM(amount),0) s FROM payments WHERE status='paid' AND currency NOT IN ('RUB','XTR')", one=True)["s"],
    }
