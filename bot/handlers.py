import random,html
from datetime import datetime,timezone,timedelta
import aiosqlite
from aiogram import Router,F
from aiogram.filters import Command,CommandStart
from aiogram.types import Message,ChatPermissions
from aiogram.exceptions import TelegramBadRequest

def register(dp,db):
 r=Router()
 async def is_admin(m):
  if m.chat.type not in ("group","supergroup"): return False
  x=await m.bot.get_chat_member(m.chat.id,m.from_user.id); return x.status in ("creator","administrator")
 def replied(m): return m.reply_to_message.from_user if m.reply_to_message else None

 @r.message(CommandStart())
 async def start(m):
  await db.ensure(m.from_user)
  await m.answer("👋 <b>Привет! Я бот для управления сообществом.</b>\n/help — список команд. Добавь меня в группу!")
 @r.message(Command("help"))
 async def help_(m):
  await m.answer("<b>Команды</b>\n/profile /balance /top /daily /work\n/pay сумма — ответом на сообщение\n/deposit сумма /withdraw сумма\n/shop /buy название /inventory\n/marry /accept /divorce\n/coin /dice\n/rules /setrules текст /setwelcome текст\n/warn /warnings /unwarn /mute [мин] /unmute /ban /unban ID /kick /purge /stats")
 @r.message(Command("profile","balance","level"))
 async def profile(m):
  await db.ensure(m.from_user); u=await db.user(m.from_user.id)
  await m.answer(f"👤 <b>{html.escape(u[2] or 'Игрок')}</b>\n🪙 Баланс: <b>{u[3]}</b>\n🏦 Банк: <b>{u[4]}</b>\n⭐ Уровень: <b>{u[6]}</b> · XP: {u[5]}")
 @r.message(Command("daily","work"))
 async def rewards(m):
  await db.ensure(m.from_user); daily=m.text.split()[0].endswith("daily")
  amount=random.randint(20,80) if not daily else 100
  status,val=await db.reward(m.from_user.id,"daily" if daily else "work",amount,86400 if daily else 3600)
  if status=="wait": await m.answer(f"⏳ Попробуй позже: примерно {val//3600} ч. {val%3600//60} мин.")
  else: await m.answer(f"🎁 Получено <b>{amount}</b> монет.")
 @r.message(Command("pay"))
 async def pay(m):
  t=replied(m); p=m.text.split()
  if not t or len(p)<2 or not p[1].isdigit(): return await m.answer("Ответь на сообщение: /pay 50")
  n=int(p[1])
  if n<1 or n>1000000 or t.id==m.from_user.id: return await m.answer("Некорректный перевод.")
  await db.ensure(m.from_user); await db.ensure(t)
  if await db.transfer(m.from_user.id,t.id,n): await m.answer(f"💸 Переведено {n} монет пользователю {t.mention_html()}.")
  else: await m.answer("Недостаточно средств.")
 @r.message(Command("deposit","withdraw"))
 async def bank(m):
  await db.ensure(m.from_user); p=m.text.split()
  if len(p)<2 or not p[1].isdigit() or int(p[1])<1:return await m.answer("Укажи сумму.")
  n=int(p[1]); dep=m.text.split()[0].endswith("deposit"); src="coins" if dep else "bank"; dst="bank" if dep else "coins"
  u=await db.user(m.from_user.id)
  if u[3 if dep else 4]<n:return await m.answer("Недостаточно средств.")
  await db.run(f"UPDATE users SET {src}={src}-?,{dst}={dst}+? WHERE id=?",(n,n,m.from_user.id)); await m.answer(f"🏦 Операция на {n} монет выполнена.")
 @r.message(Command("top"))
 async def top(m):
  rows=await db.top(); await m.answer("🏆 <b>Топ богачей</b>\n"+("\n".join(f"{i}. {html.escape(x[0] or 'Игрок')} — {x[1]} 🪙" for i,x in enumerate(rows,1)) or "Пока пусто."))
 @r.message(Command("shop"))
 async def shop(m):
  async with aiosqlite.connect(db.path) as d:
   c=await d.execute("SELECT item,price,description FROM shop ORDER BY price"); rows=await c.fetchall()
  await m.answer("🛍 <b>Магазин</b>\n"+"\n".join(f"{x[0]} — {x[1]} монет · {x[2]}" for x in rows)+"\nПокупка: /buy название")
 @r.message(Command("buy"))
 async def buy(m):
  item=m.text.partition(" ")[2].strip()
  if not item:return await m.answer("Напиши /buy название предмета")
  async with aiosqlite.connect(db.path) as d:
   await d.execute("BEGIN IMMEDIATE"); c=await d.execute("SELECT price FROM shop WHERE item=?",(item,)); p=await c.fetchone()
   if not p: await d.rollback(); return await m.answer("Предмет не найден.")
   c=await d.execute("SELECT coins FROM users WHERE id=?",(m.from_user.id,)); u=await c.fetchone()
   if not u or u[0]<p[0]: await d.rollback(); return await m.answer("Недостаточно монет.")
   await d.execute("UPDATE users SET coins=coins-? WHERE id=?",(p[0],m.from_user.id))
   await d.execute("INSERT INTO inventory VALUES(?,?,1) ON CONFLICT(user_id,item) DO UPDATE SET qty=qty+1",(m.from_user.id,item)); await d.commit()
  await m.answer("✅ Покупка успешна!")
 @r.message(Command("inventory"))
 async def inv(m):
  async with aiosqlite.connect(db.path) as d:
   c=await d.execute("SELECT item,qty FROM inventory WHERE user_id=?",(m.from_user.id,)); rows=await c.fetchall()
  await m.answer("🎒 <b>Инвентарь</b>\n"+("\n".join(f"{x} × {n}" for x,n in rows) or "Пусто."))
 @r.message(Command("marry"))
 async def marry(m):
  t=replied(m)
  if not t or t.id==m.from_user.id or t.is_bot:return await m.answer("Ответь на сообщение пользователя командой /marry.")
  async with aiosqlite.connect(db.path) as d:
   c=await d.execute("SELECT 1 FROM marriages WHERE user1 IN (?,?) OR user2 IN (?,?)",(m.from_user.id,t.id,m.from_user.id,t.id))
   if await c.fetchone():return await m.answer("Один из вас уже состоит в браке.")
   await d.execute("INSERT OR REPLACE INTO proposals VALUES(?,?,?)",(m.from_user.id,t.id,int(datetime.now(timezone.utc).timestamp()))); await d.commit()
  await m.answer(f"💍 {t.mention_html()}, тебе сделали предложение. Ответь на это сообщение: /accept")
 @r.message(Command("accept"))
 async def accept(m):
  t=replied(m)
  if not t:return await m.answer("Ответь на сообщение с предложением командой /accept.")
  async with aiosqlite.connect(db.path) as d:
   c=await d.execute("SELECT created FROM proposals WHERE user1=? AND user2=?",(t.id,m.from_user.id)); row=await c.fetchone()
   if not row:return await m.answer("Предложение не найдено.")
   if int(datetime.now(timezone.utc).timestamp())-row[0]>86400: await d.execute("DELETE FROM proposals WHERE user1=? AND user2=?",(t.id,m.from_user.id)); await d.commit(); return await m.answer("Предложение истекло.")
   await d.execute("INSERT INTO marriages(user1,user2) VALUES(?,?)",(t.id,m.from_user.id)); await d.execute("DELETE FROM proposals WHERE user1=? AND user2=?",(t.id,m.from_user.id)); await d.commit()
  await m.answer("💞 Теперь вы пара!")
 @r.message(Command("divorce"))
 async def divorce(m):
  await db.run("DELETE FROM marriages WHERE user1=? OR user2=?",(m.from_user.id,m.from_user.id)); await m.answer("💔 Статус брака обновлён.")
 @r.message(Command("coin"))
 async def coin(m): await m.answer("🪙 Выпало: <b>"+random.choice(["Орёл","Решка"])+"</b>")
 @r.message(Command("dice"))
 async def dice(m): await m.answer("🎲 "+str(random.randint(1,6)))
 @r.message(Command("setrules"))
 async def setrules(m):
  if not await is_admin(m):return await m.answer("Только администратор.")
  v=m.text.partition(" ")[2].strip()
  if not v:return await m.answer("Формат: /setrules текст")
  await db.run("INSERT INTO chats(id,title,rules) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET rules=excluded.rules",(m.chat.id,m.chat.title or "",v)); await m.answer("✅ Правила сохранены.")
 @r.message(Command("rules"))
 async def rules(m):
  async with aiosqlite.connect(db.path) as d:
   c=await d.execute("SELECT rules FROM chats WHERE id=?",(m.chat.id,)); x=await c.fetchone()
  await m.answer("📜 "+(x[0] if x else "Правила не настроены."))
 @r.message(Command("setwelcome"))
 async def setwelcome(m):
  if not await is_admin(m):return await m.answer("Только администратор.")
  v=m.text.partition(" ")[2].strip()
  if not v:return await m.answer("Формат: /setwelcome текст (можно {name})")
  await db.run("INSERT INTO chats(id,title,welcome) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET welcome=excluded.welcome",(m.chat.id,m.chat.title or "",v)); await m.answer("Приветствие сохранено.")
 @r.message(F.new_chat_members)
 async def welcome(m):
  async with aiosqlite.connect(db.path) as d:
   c=await d.execute("SELECT welcome FROM chats WHERE id=?",(m.chat.id,)); x=await c.fetchone()
  for u in m.new_chat_members:
   if not u.is_bot: await m.answer((x[0] if x else "Добро пожаловать, {name}!").replace("{name}",html.escape(u.first_name)))
 @r.message(Command("warn"))
 async def warn(m):
  if not await is_admin(m):return await m.answer("Только администратор.")
  t=replied(m)
  if not t:return await m.answer("Ответь на пользователя: /warn причина")
  reason=m.text.partition(" ")[2].strip() or "Не указана"
  await db.run("INSERT INTO warnings(chat_id,user_id,admin_id,reason) VALUES(?,?,?,?)",(m.chat.id,t.id,m.from_user.id,reason))
  async with aiosqlite.connect(db.path) as d:
   c=await d.execute("SELECT COUNT(*) FROM warnings WHERE chat_id=? AND user_id=?",(m.chat.id,t.id)); n=(await c.fetchone())[0]
  await m.answer(f"⚠️ {t.mention_html()} — предупреждение {n}. Причина: {html.escape(reason)}")
 @r.message(Command("warnings"))
 async def warnings(m):
  t=replied(m) or m.from_user
  async with aiosqlite.connect(db.path) as d:
   c=await d.execute("SELECT COUNT(*) FROM warnings WHERE chat_id=? AND user_id=?",(m.chat.id,t.id)); n=(await c.fetchone())[0]
  await m.answer(f"⚠️ Предупреждений: {n}")
 @r.message(Command("unwarn"))
 async def unwarn(m):
  if not await is_admin(m):return await m.answer("Только администратор.")
  t=replied(m)
  if not t:return await m.answer("Ответь на пользователя: /unwarn")
  async with aiosqlite.connect(db.path) as d:
   c=await d.execute("SELECT id FROM warnings WHERE chat_id=? AND user_id=? ORDER BY id DESC LIMIT 1",(m.chat.id,t.id)); x=await c.fetchone()
   if x: await d.execute("DELETE FROM warnings WHERE id=?",(x[0],)); await d.commit()
  await m.answer("Последнее предупреждение снято." if x else "Предупреждений нет.")
 @r.message(Command("mute","unmute","ban","kick"))
 async def moderation(m):
  if not await is_admin(m):return await m.answer("Только администратор.")
  t=replied(m); cmd=m.text.split()[0].split("@")[0]
  if cmd!="/unban" and not t:return await m.answer("Ответь на сообщение пользователя.")
  try:
   if cmd=="/mute":
    p=m.text.split(); mins=int(p[1]) if len(p)>1 and p[1].isdigit() else 10; mins=max(1,min(mins,10080))
    await m.bot.restrict_chat_member(m.chat.id,t.id,permissions=ChatPermissions(can_send_messages=False),until_date=datetime.now(timezone.utc)+timedelta(minutes=mins)); msg=f"🔇 Мут на {mins} мин."
   elif cmd=="/unmute":
    await m.bot.restrict_chat_member(m.chat.id,t.id,permissions=ChatPermissions(can_send_messages=True,can_send_audios=True,can_send_documents=True,can_send_photos=True,can_send_videos=True,can_send_video_notes=True,can_send_voice_notes=True,can_send_polls=True,can_send_other_messages=True,can_add_web_page_previews=True)); msg="🔊 Мут снят."
   else:
    await m.bot.ban_chat_member(m.chat.id,t.id)
    if cmd=="/kick":await m.bot.unban_chat_member(m.chat.id,t.id)
    msg="Пользователь исключён." if cmd=="/kick" else "Пользователь заблокирован."
   await m.answer(msg)
  except TelegramBadRequest: await m.answer("Не удалось выполнить действие. Проверь права бота.")
 @r.message(Command("unban"))
 async def unban(m):
  if not await is_admin(m):return await m.answer("Только администратор.")
  p=m.text.split()
  if len(p)<2 or not p[1].isdigit():return await m.answer("Формат: /unban user_id")
  await m.bot.unban_chat_member(m.chat.id,int(p[1])); await m.answer("Блокировка снята.")
 @r.message(Command("purge"))
 async def purge(m):
  if not await is_admin(m):return await m.answer("Только администратор.")
  if not m.reply_to_message:return await m.answer("Ответь на первое сообщение для удаления.")
  first=m.reply_to_message.message_id; last=m.message_id
  if last-first>100:return await m.answer("Лимит — 100 сообщений за раз.")
  for mid in range(first,last+1):
   try:await m.bot.delete_message(m.chat.id,mid)
   except TelegramBadRequest:pass
 @r.message(Command("stats"))
 async def stats(m):
  async with aiosqlite.connect(db.path) as d:
   c=await d.execute("SELECT COUNT(*) FROM users"); u=(await c.fetchone())[0]
   c=await d.execute("SELECT COUNT(*) FROM warnings WHERE chat_id=?",(m.chat.id,)); w=(await c.fetchone())[0]
  await m.answer(f"📊 Зарегистрировано пользователей: {u}\nПредупреждений в группе: {w}")
 @r.message(F.chat.type.in_({"group","supergroup"}))
 async def activity(m):
  if not m.from_user or m.from_user.is_bot:return
  await db.ensure(m.from_user); level=await db.xp(m.from_user.id,2)
  if level:await m.reply(f"🎉 Новый уровень: <b>{level}</b>!")
 dp.include_router(r)
