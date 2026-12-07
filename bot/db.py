import aiosqlite
from pathlib import Path
from datetime import datetime,timezone

class Database:
 def __init__(self,path): self.path=path
 async def init(self):
  Path(self.path).parent.mkdir(parents=True,exist_ok=True)
  async with aiosqlite.connect(self.path) as d:
   await d.executescript("""
   PRAGMA journal_mode=WAL;
   CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT,name TEXT,coins INTEGER NOT NULL DEFAULT 100,bank INTEGER NOT NULL DEFAULT 0,xp INTEGER NOT NULL DEFAULT 0,level INTEGER NOT NULL DEFAULT 1,last_daily INTEGER DEFAULT 0,last_work INTEGER DEFAULT 0);
   CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY,title TEXT,welcome TEXT DEFAULT 'Добро пожаловать, {name}!',rules TEXT DEFAULT 'Правила не настроены.',welcome_on INTEGER DEFAULT 1);
   CREATE TABLE IF NOT EXISTS warnings(id INTEGER PRIMARY KEY AUTOINCREMENT,chat_id INTEGER,user_id INTEGER,admin_id INTEGER,reason TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
   CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY AUTOINCREMENT,sender INTEGER,receiver INTEGER,amount INTEGER,note TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
   CREATE TABLE IF NOT EXISTS inventory(user_id INTEGER,item TEXT,qty INTEGER DEFAULT 1,PRIMARY KEY(user_id,item));
   CREATE TABLE IF NOT EXISTS marriages(user1 INTEGER UNIQUE,user2 INTEGER UNIQUE,since TEXT DEFAULT CURRENT_TIMESTAMP);
   CREATE TABLE IF NOT EXISTS proposals(user1 INTEGER,user2 INTEGER,created INTEGER,PRIMARY KEY(user1,user2));
   CREATE TABLE IF NOT EXISTS shop(item TEXT PRIMARY KEY,price INTEGER,description TEXT);
   """)
   await d.executemany("INSERT OR IGNORE INTO shop VALUES(?,?,?)",[("🌹 Роза",30,"Подарок"),("🧸 Мишка",120,"Плюшевый подарок"),("💎 Кристалл",500,"Коллекционный предмет"),("👑 Корона",1200,"Символ статуса")])
   await d.commit()
 async def run(self,q,args=()):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute(q,args); await d.commit(); return c
 async def ensure(self,u):
  await self.run("INSERT INTO users(id,username,name) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET username=excluded.username,name=excluded.name",(u.id,u.username,u.first_name or ""))
 async def user(self,uid):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute("SELECT id,username,name,coins,bank,xp,level,last_daily,last_work FROM users WHERE id=?",(uid,)); return await c.fetchone()
 async def reward(self,uid,kind,amount,cooldown):
  now=int(datetime.now(timezone.utc).timestamp()); col="last_daily" if kind=="daily" else "last_work"
  async with aiosqlite.connect(self.path) as d:
   await d.execute("BEGIN IMMEDIATE")
   c=await d.execute(f"SELECT {col} FROM users WHERE id=?",(uid,)); row=await c.fetchone()
   if not row: await d.rollback(); return ("missing",0)
   left=row[0]+cooldown-now
   if left>0: await d.rollback(); return ("wait",left)
   await d.execute(f"UPDATE users SET coins=coins+?,{col}=? WHERE id=?",(amount,now,uid)); await d.commit()
   return ("ok",amount)
 async def transfer(self,a,b,n):
  async with aiosqlite.connect(self.path) as d:
   await d.execute("BEGIN IMMEDIATE")
   c=await d.execute("SELECT coins FROM users WHERE id=?",(a,)); x=await c.fetchone()
   if not x or x[0]<n: await d.rollback(); return False
   await d.execute("UPDATE users SET coins=coins-? WHERE id=?",(n,a)); await d.execute("UPDATE users SET coins=coins+? WHERE id=?",(n,b))
   await d.execute("INSERT INTO transactions(sender,receiver,amount,note) VALUES(?,?,?,'transfer')",(a,b,n)); await d.commit(); return True
 async def xp(self,uid,n):
  await self.run("UPDATE users SET xp=xp+? WHERE id=?",(n,uid)); u=await self.user(uid)
  if not u:return None
  level=int((u[5]//100)**0.5)+1
  if level>u[6]: await self.run("UPDATE users SET level=? WHERE id=?",(level,uid)); return level
 async def top(self):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute("SELECT name,coins FROM users ORDER BY coins DESC LIMIT 10"); return await c.fetchall()
