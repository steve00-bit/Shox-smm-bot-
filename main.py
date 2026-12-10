import os, json, hmac, hashlib, time, logging
from urllib.parse import parse_qsl
from contextlib import asynccontextmanager
import asyncpg
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters

logging.basicConfig(level=logging.INFO)
log=logging.getLogger("shox")
TOKEN=os.getenv("BOT_TOKEN",""); ADMINS={int(x) for x in os.getenv("ADMIN_IDS","").split(",") if x.strip().isdigit()}
DB=os.getenv("DATABASE_URL",""); URL=os.getenv("APP_URL","").rstrip("/")
SECRET=os.getenv("WEBHOOK_SECRET",""); PAYMENT=os.getenv("PAYMENT_DETAILS","To‘lov rekvizitlari admin tomonidan sozlanadi.")
SERVICES={
 "audit":{"name":"Profil auditi","price":15000,"eta":"1–2 soat","q":["Profil username yoki havolasi?","Profil maqsadi?","Nimalarni tekshirish kerak?"]},
 "content":{"name":"Kontent reja","price":18000,"eta":"2–3 soat","q":["Qaysi soha yoki biznes?","Qaysi platforma?","Maqsadli auditoriya kim?","Qo‘shimcha talablaringiz?"]},
 "design":{"name":"Post dizayni","price":25000,"eta":"2–3 soat","q":["Post nima haqida?","Qaysi platforma uchun?","Post matni?","Rang va uslub bo‘yicha istak?"]},
 "video":{"name":"Video montaj","price":30000,"eta":"3–4 soat","q":["Video nima haqida?","Montaj uslubi?","Davomiyligi?","Musiqa yoki ovoz kerakmi?","Materiallaringiz haqida izoh yuboring."]},
 "consult":{"name":"SMM konsultatsiya","price":15000,"eta":"2 soat ichida","q":["Qaysi soha?","Muammo yoki savolingiz?","Qaysi platforma bo‘yicha maslahat kerak?"]}
}
pool=None; botapp=None; broadcast={}; admin_wait={}
SCHEMA="""
CREATE TABLE IF NOT EXISTS users(user_id BIGINT PRIMARY KEY,username TEXT,first_name TEXT,last_name TEXT,balance BIGINT NOT NULL DEFAULT 0,started BOOLEAN NOT NULL DEFAULT TRUE,created_at TIMESTAMPTZ DEFAULT NOW());
CREATE TABLE IF NOT EXISTS payments(id BIGSERIAL PRIMARY KEY,user_id BIGINT REFERENCES users(user_id),amount BIGINT,status TEXT DEFAULT 'pending',receipt_file_id TEXT,reject_reason TEXT,created_at TIMESTAMPTZ DEFAULT NOW());
CREATE TABLE IF NOT EXISTS orders(id BIGSERIAL PRIMARY KEY,user_id BIGINT REFERENCES users(user_id),service_id TEXT,service_name TEXT,price BIGINT,eta TEXT,details JSONB,status TEXT DEFAULT 'new',created_at TIMESTAMPTZ DEFAULT NOW(),updated_at TIMESTAMPTZ DEFAULT NOW());
"""
def admin(uid): return uid in ADMINS
def nickname(u): return " ".join(x for x in [u.first_name,u.last_name] if x) or "Ism ko‘rsatilmagan"
async def save_user(u):
 async with pool.acquire() as c:
  await c.execute("""INSERT INTO users(user_id,username,first_name,last_name) VALUES($1,$2,$3,$4)
  ON CONFLICT(user_id) DO UPDATE SET username=EXCLUDED.username,first_name=EXCLUDED.first_name,last_name=EXCLUDED.last_name,started=TRUE""",u.id,u.username,u.first_name,u.last_name)
async def notify_order(context,u,oid,s,details):
 uname="@"+u.username if u.username else "mavjud emas"
 txt=f"🆕 YANGI BUYURTMA #{oid}\n\n🆔 ID: {u.id}\n🔗 Username: {uname}\n👤 Nickname: {nickname(u)}\n\n📦 Xizmat: {s['name']}\n💰 Narxi: {s['price']:,} so‘m\n⏳ Muddat: {s['eta']}\n\n📝 Tafsilotlar:\n"+"\n".join(f"{k}: {v}" for k,v in details.items())
 kb=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Qabul qilish",callback_data=f"oa:{oid}"),InlineKeyboardButton("❌ Rad etish",callback_data=f"or:{oid}")],[InlineKeyboardButton("🏁 Bajarildi",callback_data=f"od:{oid}")]])
 for aid in ADMINS: await context.bot.send_message(aid,txt,reply_markup=kb)
async def start(update,ctx):
 await save_user(update.effective_user)
 rows=[]
 if URL: rows.append([InlineKeyboardButton("🚀 SHOX SMM Mini App",web_app=WebAppInfo(url=URL))])
 rows += [[InlineKeyboardButton("📦 Xizmatlar",callback_data="services")],[InlineKeyboardButton("💰 Balansni to‘ldirish",callback_data="topup")],[InlineKeyboardButton("👤 Profilim",callback_data="profile"),InlineKeyboardButton("📋 Buyurtmalarim",callback_data="orders")]]
 await update.message.reply_text("👑 SHOX SMM ga xush kelibsiz!",reply_markup=InlineKeyboardMarkup(rows))
async def admin_panel(update,ctx):
 if not admin(update.effective_user.id): return
 kb=InlineKeyboardMarkup([[InlineKeyboardButton("📦 Buyurtmalar",callback_data="aorders")],[InlineKeyboardButton("👥 Barcha foydalanuvchilar",callback_data="users:0")],[InlineKeyboardButton("🔎 Foydalanuvchini qidirish",callback_data="search")],[InlineKeyboardButton("📣 Reklama",callback_data="ad")]])
 await update.message.reply_text("👑 SHOX SMM ADMIN PANEL",reply_markup=kb)
async def command_admin(update,ctx):
 if not admin(update.effective_user.id): return
 cmd=update.message.text.split()[0].split("@")[0]
 if cmd=="/reklama":
  ctx.user_data["broadcast_collect"]=True
  return await update.message.reply_text("Yuboriladigan reklama matni, rasm, video yoki faylni yuboring. Keyin tasdiqlash oynasi chiqadi.")
 if cmd=="/find":
  if not ctx.args: return await update.message.reply_text("Foydalanish: /find ID yoki username")
  term=ctx.args[0].lstrip("@")
  async with pool.acquire() as c:
   row=await (c.fetchrow("SELECT * FROM users WHERE user_id=$1",int(term)) if term.isdigit() else c.fetchrow("SELECT * FROM users WHERE lower(username)=lower($1)",term))
  if not row: return await update.message.reply_text("Foydalanuvchi topilmadi.")
  ctx.user_data["target"]=row["user_id"]
  return await update.message.reply_text(f"ID: {row['user_id']}\nUsername: @{row['username'] or 'yo‘q'}\nNickname: {' '.join(x for x in [row['first_name'],row['last_name']] if x)}\nBalans: {row['balance']:,} so‘m\nKeyingi yuborgan xabaringiz mijozga jo‘natiladi.")
 if cmd=="/sendproject":
  if not ctx.args or not ctx.args[0].isdigit(): return await update.message.reply_text("Foydalanish: /sendproject USER_ID")
  ctx.user_data["target"]=int(ctx.args[0]); return await update.message.reply_text("Endi mijozga yuboriladigan matn, rasm, video yoki faylni yuboring.")
 if cmd=="/users": return await list_users(update,ctx,0)
async def list_users(update,ctx,offset):
 async with pool.acquire() as c:
  rows=await c.fetch("SELECT * FROM users ORDER BY created_at DESC LIMIT 10 OFFSET $1",offset); total=await c.fetchval("SELECT count(*) FROM users")
 lines=[f"👥 Barcha foydalanuvchilar: {total}"]
 buttons=[]
 for r in rows:
  name=" ".join(x for x in [r["first_name"],r["last_name"]] if x) or "Foydalanuvchi"
  uname="@"+r["username"] if r["username"] else "username yo‘q"
  lines.append(f"\n{name} · {uname}\nID: {r['user_id']} · Balans: {r['balance']:,} so‘m")
  if r["username"]: buttons.append([InlineKeyboardButton(f"{name} ({uname})",url=f"https://t.me/{r['username']}")])
 nav=[]
 if offset: nav.append(InlineKeyboardButton("⬅️",callback_data=f"users:{max(0,offset-10)}"))
 if offset+10<total: nav.append(InlineKeyboardButton("➡️",callback_data=f"users:{offset+10}"))
 if nav: buttons.append(nav)
 await update.effective_message.reply_text("\n".join(lines),reply_markup=InlineKeyboardMarkup(buttons) if buttons else None)
async def cb(update,ctx):
 q=update.callback_query; d=q.data; await q.answer()
 if d=="services":
  kb=[[InlineKeyboardButton(f"{s['name']} · {s['price']:,} so‘m · {s['eta']}",callback_data=f"svc:{k}")] for k,s in SERVICES.items()]
  return await q.message.reply_text("Xizmatni tanlang:",reply_markup=InlineKeyboardMarkup(kb))
 if d.startswith("svc:"):
  sid=d.split(":")[1]; s=SERVICES[sid]
  async with pool.acquire() as c: row=await c.fetchrow("SELECT balance FROM users WHERE user_id=$1",q.from_user.id)
  if not row or row["balance"]<s["price"]:
   return await q.message.reply_text(f"{s['name']} narxi {s['price']:,} so‘m. Balansingiz yetarli emas. Avval balansni to‘ldiring.",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("💰 Balansni to‘ldirish",callback_data="topup")]]))
  ctx.user_data.update(service=sid,answers=[],qi=0)
  return await q.message.reply_text("⚠️ Buyurtmada kamchiliklar bo‘lmasligi uchun bir nechta savollarga javob berishingizni so‘raymiz. Iltimos, aniq va batafsil javob bering.",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Ha, boshlash",callback_data="intake"),InlineKeyboardButton("❌ Bekor qilish",callback_data="cancel")]]))
 if d=="intake":
  sid=ctx.user_data.get("service")
  if sid not in SERVICES:return
  return await q.message.reply_text("❓ "+SERVICES[sid]["q"][0])
 if d=="topup":
  ctx.user_data["state"]="amount"; return await q.message.reply_text("Balansni qancha so‘mga to‘ldirmoqchisiz? Summani raqam bilan yuboring.")
 if d=="profile":
  async with pool.acquire() as c:r=await c.fetchrow("SELECT * FROM users WHERE user_id=$1",q.from_user.id)
  return await q.message.reply_text(f"ID: {q.from_user.id}\nUsername: @{q.from_user.username or 'yo‘q'}\nBalans: {r['balance']:,} so‘m")
 if d=="orders":
  async with pool.acquire() as c:rs=await c.fetch("SELECT id,service_name,price,status,eta FROM orders WHERE user_id=$1 ORDER BY id DESC LIMIT 10",q.from_user.id)
  return await q.message.reply_text("\n".join(f"#{r['id']} {r['service_name']} · {r['price']:,} · {r['status']} · {r['eta']}" for r in rs) or "Buyurtmalar yo‘q.")
 if d=="cancel": ctx.user_data.clear(); return await q.message.reply_text("Bekor qilindi. /start")
 if d=="search":
  ctx.user_data["search"]=True; return await q.message.reply_text("Qidirish uchun Telegram ID yoki username yuboring.")
 if d=="ad":
  ctx.user_data["broadcast_collect"]=True; return await q.message.reply_text("Reklama matni, rasm, video yoki faylni yuboring.")
 if d.startswith("users:"): return await list_users(update,ctx,int(d.split(":")[1]))
 if d=="aorders":
  async with pool.acquire() as c:rs=await c.fetch("SELECT * FROM orders ORDER BY id DESC LIMIT 10")
  for o in rs:
   kb=InlineKeyboardMarkup([[InlineKeyboardButton("Qabul qilish",callback_data=f"oa:{o['id']}"),InlineKeyboardButton("Rad etish",callback_data=f"or:{o['id']}")],[InlineKeyboardButton("Bajarildi",callback_data=f"od:{o['id']}")]])
   await q.message.reply_text(f"#{o['id']} {o['service_name']} · ID {o['user_id']} · {o['status']}",reply_markup=kb)
  return
 if d.startswith(("oa:","od:","or:")):
  if not admin(q.from_user.id):return
  act,oid=d.split(":"); oid=int(oid)
  if act=="or": ctx.user_data["reject_order"]=oid; return await q.message.reply_text("Rad etish sababini yuboring.")
  status="accepted" if act=="oa" else "completed"
  async with pool.acquire() as c:o=await c.fetchrow("UPDATE orders SET status=$1,updated_at=NOW() WHERE id=$2 RETURNING *",status,oid)
  if o:
   if act=="od": await q.get_bot().send_message(o["user_id"],f"🏁 Buyurtmangiz #{oid} bajarildi. Rahmat!")
   else: await q.get_bot().send_message(o["user_id"],f"✅ Buyurtmangiz #{oid} qabul qilindi.")
  return
 if d.startswith("payok:") or d.startswith("payno:"):
  if not admin(q.from_user.id):return
  act,pid=d.split(":");pid=int(pid)
  async with pool.acquire() as c:p=await c.fetchrow("SELECT * FROM payments WHERE id=$1 FOR UPDATE",pid)
  if not p or p["status"]!="pending":return await q.answer("To‘lov avval ko‘rib chiqilgan.",show_alert=True)
  if act=="payno":ctx.user_data["reject_payment"]=pid;return await q.message.reply_text("To‘lovni rad etish sababini yozing.")
  async with pool.acquire() as c:
   async with c.transaction():
    await c.execute("UPDATE payments SET status='approved' WHERE id=$1 AND status='pending'",pid)
    await c.execute("UPDATE users SET balance=balance+$1 WHERE user_id=$2",p["amount"],p["user_id"])
  await q.get_bot().send_message(p["user_id"],f"✅ To‘lovingiz tasdiqlandi. Balansingizga {p['amount']:,} so‘m qo‘shildi.")
  return await q.edit_message_caption((q.message.caption or "")+"\n\n✅ TASDIQLANDI")
 if d.startswith("broadcast:"):
  if not admin(q.from_user.id):return
  if d.endswith("cancel"):broadcast.pop(q.from_user.id,None);return await q.edit_message_text("Reklama bekor qilindi.")
  payload=broadcast.get(q.from_user.id)
  if not payload:return
  async with pool.acquire() as c:ids=await c.fetch("SELECT user_id FROM users WHERE started=TRUE")
  sent=failed=0
  for r in ids:
   try: await q.get_bot().copy_message(r["user_id"],payload["chat_id"],payload["message_id"]);sent+=1
   except: failed+=1
  broadcast.pop(q.from_user.id,None)
  return await q.edit_message_text(f"Yakunlandi. Yetkazildi: {sent}; yetkazilmadi: {failed}.")
async def message_handler(update,ctx):
 m=update.message;u=update.effective_user;await save_user(u)
 text=m.text or m.caption or ""
 if admin(u.id) and ctx.user_data.get("search"):
  ctx.user_data.pop("search",None);term=text.strip().lstrip("@")
  async with pool.acquire() as c:
   r=await (c.fetchrow("SELECT * FROM users WHERE user_id=$1",int(term)) if term.isdigit() else c.fetchrow("SELECT * FROM users WHERE lower(username)=lower($1)",term))
  if not r:return await m.reply_text("Foydalanuvchi topilmadi.")
  ctx.user_data["target"]=r["user_id"]
  return await m.reply_text(f"Topildi: ID {r['user_id']} · @{r['username'] or 'yo‘q'} · {r['balance']:,} so‘m\nKeyingi xabaringiz shu foydalanuvchiga yuboriladi.")
 if admin(u.id) and "reject_payment" in ctx.user_data:
  pid=ctx.user_data.pop("reject_payment")
  async with pool.acquire() as c:p=await c.fetchrow("UPDATE payments SET status='rejected',reject_reason=$1 WHERE id=$2 AND status='pending' RETURNING *",text,pid)
  if p:await ctx.bot.send_message(p["user_id"],f"❌ To‘lov rad etildi. Sabab: {text}")
  return await m.reply_text("To‘lov bo‘yicha javob yuborildi.")
 if admin(u.id) and "reject_order" in ctx.user_data:
  oid=ctx.user_data.pop("reject_order")
  async with pool.acquire() as c:
   async with c.transaction():
    o=await c.fetchrow("UPDATE orders SET status='rejected',updated_at=NOW() WHERE id=$1 RETURNING *",oid)
    if o:await c.execute("UPDATE users SET balance=balance+$1 WHERE user_id=$2",o["price"],o["user_id"])
  if o:await ctx.bot.send_message(o["user_id"],f"❌ Buyurtma rad etildi. Sabab: {text}. Pul balansga qaytarildi.")
  return await m.reply_text("Buyurtma rad etildi.")
 if admin(u.id) and "target" in ctx.user_data:
  target=ctx.user_data.pop("target")
  try:await ctx.bot.copy_message(target,m.chat_id,m.message_id);return await m.reply_text("Xabar/l loyiha mijozga yuborildi.")
  except Exception as e:return await m.reply_text(f"Yuborilmadi: {e}")
 if admin(u.id) and ctx.user_data.get("broadcast_collect"):
  ctx.user_data.pop("broadcast_collect",None);broadcast[u.id]={"chat_id":m.chat_id,"message_id":m.message_id}
  return await m.reply_text("Xabar ko‘rib chiqilsin. Barcha botni ishga tushirgan foydalanuvchilarga yuborilsinmi?",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📣 Yuborish",callback_data="broadcast:send"),InlineKeyboardButton("Bekor qilish",callback_data="broadcast:cancel")]]))
 state=ctx.user_data.get("state")
 if state=="amount":
  try:amount=int(text.replace(" ",""))
  except:return await m.reply_text("Summani raqam bilan kiriting.")
  if not 1000<=amount<=10000000:return await m.reply_text("1 000–10 000 000 so‘m kiriting.")
  async with pool.acquire() as c:p=await c.fetchrow("INSERT INTO payments(user_id,amount) VALUES($1,$2) RETURNING id",u.id,amount)
  ctx.user_data.update(state="receipt",payment_id=p["id"],payment_amount=amount)
  return await m.reply_text(f"💳 {amount:,} so‘m\n{PAYMENT}\nChekni rasm yoki PDF sifatida yuboring.")
 if state=="receipt":
  fid=m.photo[-1].file_id if m.photo else (m.document.file_id if m.document else None)
  if not fid:return await m.reply_text("Chekni rasm yoki hujjat qilib yuboring.")
  pid=ctx.user_data["payment_id"]
  async with pool.acquire() as c:await c.execute("UPDATE payments SET receipt_file_id=$1 WHERE id=$2",fid,pid)
  kb=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Qabul qilish",callback_data=f"payok:{pid}"),InlineKeyboardButton("❌ Rad etish",callback_data=f"payno:{pid}")]])
  for aid in ADMINS:
   cap=f"🧾 TO‘LOV CHEKI #{pid}\nID: {u.id}\nUsername: @{u.username or 'yo‘q'}\nNickname: {nickname(u)}\nSumma: {ctx.user_data['payment_amount']:,} so‘m"
   if m.photo:await ctx.bot.send_photo(aid,fid,caption=cap,reply_markup=kb)
   else:await ctx.bot.send_document(aid,fid,caption=cap,reply_markup=kb)
  ctx.user_data.clear();return await m.reply_text("Chek adminga yuborildi. Tekshiruv natijasi xabar qilinadi.")
 if ctx.user_data.get("service") and "qi" in ctx.user_data:
  sid=ctx.user_data["service"];ctx.user_data["answers"].append(text or "[Media biriktirildi]");ctx.user_data["qi"]+=1
  qs=SERVICES[sid]["q"];i=ctx.user_data["qi"]
  if i<len(qs):return await m.reply_text(f"❓ {i+1}/{len(qs)}. {qs[i]}")
  s=SERVICES[sid];answers=ctx.user_data["answers"]
  summary="\n".join(f"{j+1}. {a}" for j,a in enumerate(answers))
  ctx.user_data["ready_order"]={"sid":sid,"answers":answers}
  return await m.reply_text(f"📋 Buyurtma:\n{s['name']} · {s['price']:,} so‘m · {s['eta']}\n{summary}\n\nTasdiqlaysizmi? /tasdiq yoki /bekor")
async def confirm(update,ctx):
 data=ctx.user_data.pop("ready_order",None)
 if not data:return await update.message.reply_text("Tasdiqlash uchun buyurtma topilmadi.")
 sid=data["sid"];s=SERVICES[sid];u=update.effective_user
 async with pool.acquire() as c:
  async with c.transaction():
   row=await c.fetchrow("SELECT balance FROM users WHERE user_id=$1 FOR UPDATE",u.id)
   if not row or row["balance"]<s["price"]:return await update.message.reply_text("Balans yetarli emas.")
   await c.execute("UPDATE users SET balance=balance-$1 WHERE user_id=$2",s["price"],u.id)
   details={f"Javob {i+1}":v for i,v in enumerate(data["answers"])}
   o=await c.fetchrow("INSERT INTO orders(user_id,service_id,service_name,price,eta,details) VALUES($1,$2,$3,$4,$5,$6::jsonb) RETURNING id",u.id,sid,s["name"],s["price"],s["eta"],json.dumps(details,ensure_ascii=False))
 await update.message.reply_text(f"✅ Buyurtma #{o['id']} adminga yuborildi.")
 await notify_order(ctx,u,o["id"],s,details);ctx.user_data.clear()
async def init(application):
 global pool
 if not DB:raise RuntimeError("DATABASE_URL missing")
 pool=await asyncpg.create_pool(DB.replace("postgres://","postgresql://",1),min_size=1,max_size=5)
 async with pool.acquire() as c:await c.execute(SCHEMA)
 if URL:await application.bot.set_webhook(URL+"/telegram/webhook",secret_token=SECRET or None)
@asynccontextmanager
async def lifespan(app):
 global botapp
 if TOKEN:
  botapp=Application.builder().token(TOKEN).build()
  botapp.add_handler(CommandHandler("start",start));botapp.add_handler(CommandHandler("admin",admin_panel))
  botapp.add_handler(CommandHandler(["reklama","find","sendproject","users"],command_admin))
  botapp.add_handler(CommandHandler("tasdiq",confirm))
  botapp.add_handler(CommandHandler("bekor",lambda u,c: u.message.reply_text("Buyurtma bekor qilindi.")))
  botapp.add_handler(CallbackQueryHandler(cb));botapp.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND,message_handler))
  await botapp.initialize();await init(botapp);await botapp.start()
 yield
 if botapp:await botapp.stop();await botapp.shutdown()
 if pool:await pool.close()
app=FastAPI(title="SHOX SMM",lifespan=lifespan);app.mount("/static",StaticFiles(directory="static"),name="static")
@app.get("/")
async def home():return FileResponse("static/index.html")
@app.get("/health")
async def health():return {"status":"ok"}
@app.post("/telegram/webhook")
async def webhook(request:Request):
 if SECRET and request.headers.get("X-Telegram-Bot-Api-Secret-Token")!=SECRET:raise HTTPException(403,"Forbidden")
 if not botapp:raise HTTPException(503,"Bot not ready")
 update=Update.de_json(await request.json(),botapp.bot);await botapp.update_queue.put(update);return {"ok":True}
def verify(initdata):
 try:
  p=dict(parse_qsl(initdata,keep_blank_values=True));h=p.pop("hash")
  check="\n".join(f"{k}={v}" for k,v in sorted(p.items()))
  sec=hmac.new(b"WebAppData",TOKEN.encode(),hashlib.sha256).digest()
  if not hmac.compare_digest(hmac.new(sec,check.encode(),hashlib.sha256).hexdigest(),h):return None
  if time.time()-int(p["auth_date"])>86400:return None
  return json.loads(p["user"])
 except:return None
async def miniuser(req):
 d=verify(req.headers.get("X-Telegram-Init-Data",""))
 if not d:raise HTTPException(401,"Mini App’ni Telegram ichidan oching.")
 async with pool.acquire() as c:
  await c.execute("INSERT INTO users(user_id,username,first_name,last_name) VALUES($1,$2,$3,$4) ON CONFLICT(user_id) DO UPDATE SET username=EXCLUDED.username,first_name=EXCLUDED.first_name,last_name=EXCLUDED.last_name",int(d["id"]),d.get("username"),d.get("first_name"),d.get("last_name"))
  return await c.fetchrow("SELECT * FROM users WHERE user_id=$1",int(d["id"]))
@app.get("/api/bootstrap")
async def bootstrap(req:Request):
 u=await miniuser(req);return {"user":{"id":u["user_id"],"username":u["username"],"name":" ".join(x for x in [u["first_name"],u["last_name"]] if x),"balance":u["balance"]},"services":[{"id":k,"name":v["name"],"price":v["price"],"eta":v["eta"],"questions":v["q"]} for k,v in SERVICES.items()]}
@app.get("/api/orders")
async def orders(req:Request):
 u=await miniuser(req)
 async with pool.acquire() as c:rs=await c.fetch("SELECT id,service_name,price,eta,status FROM orders WHERE user_id=$1 ORDER BY id DESC LIMIT 30",u["user_id"])
 return {"orders":[dict(r) for r in rs]}
@app.post("/api/orders")
async def create_order(req:Request):
 u=await miniuser(req);b=await req.json();sid=b.get("service_id");answers=b.get("answers")
 if sid not in SERVICES or not isinstance(answers,list) or len(answers)!=len(SERVICES[sid]["q"]) or any(not str(x).strip() for x in answers):raise HTTPException(400,"Savollarga to‘liq javob bering.")
 s=SERVICES[sid]
 async with pool.acquire() as c:
  async with c.transaction():
   r=await c.fetchrow("SELECT balance FROM users WHERE user_id=$1 FOR UPDATE",u["user_id"])
   if r["balance"]<s["price"]:raise HTTPException(402,"Balans yetarli emas.")
   await c.execute("UPDATE users SET balance=balance-$1 WHERE user_id=$2",s["price"],u["user_id"])
   det={f"Javob {i+1}":str(v) for i,v in enumerate(answers)}
   o=await c.fetchrow("INSERT INTO orders(user_id,service_id,service_name,price,eta,details) VALUES($1,$2,$3,$4,$5,$6::jsonb) RETURNING id",u["user_id"],sid,s["name"],s["price"],s["eta"],json.dumps(det,ensure_ascii=False))
 if botapp:
  chat=await botapp.bot.get_chat(u["user_id"])
  await notify_order(type("C",(),{"bot":botapp.bot})(),chat,o["id"],s,det)
  await botapp.bot.send_message(u["user_id"],f"✅ Buyurtmangiz #{o['id']} adminga yuborildi.")
 return {"ok":True,"order_id":o["id"]}
