import os, json, sqlite3, logging, asyncio, urllib.request, urllib.error
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
BOT_TOKEN = os.getenv('BOT_TOKEN', '').strip()
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '').strip()
ADMIN_IDS = {int(x.strip()) for x in os.getenv('ADMIN_IDS','').split(',') if x.strip().isdigit()}
DB_PATH = os.getenv('DB_PATH', '/data/shoxsmm.db' if Path('/data').exists() else 'shoxsmm.db')
CARD_HOLDER = os.getenv('CARD_HOLDER', 'Islomov Shoxrux')
UZCARD_NUMBER = os.getenv('UZCARD_NUMBER', '')
HUMO_NUMBER = os.getenv('HUMO_NUMBER', '')
GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash')
CHANNELS = [('@ShoxSMM_News','https://t.me/ShoxSMM_News','⚡ SHOX SMM News'),('@marvel_mafia2','https://t.me/marvel_mafia2','🦸 Marvel Mafia')]
SERVICES = {
 'post': ('Instagram post matni',10000,'1–2 soat'),
 'ad': ('Reklama matni',15000,'1–2 soat'),
 'tgpost': ('Telegram post tayyorlash',12000,'1–2 soat'),
 'plan7': ('Kontent-reja (7 kunlik)',25000,'2–3 soat'),
 'plan30': ('Kontent-reja (30 kunlik)',60000,'1 kun'),
 'bio': ('Instagram bio tayyorlash',10000,'1 soat'),
 'strategy': ('SMM strategiya',50000,'1–2 kun'),
 'design': ('Post dizayni',25000,'2–3 soat'),
 'audit': ('Profil auditi',15000,'1–2 soat'),
}
REASONS={'fake':'Soxta chek','date':'Sanasi noma’lum','blur':'Chek xira / o‘qilmaydi','amount':'Summa mos emas'}

def money(n): return f"{int(n):,}".replace(',',' ')+' so‘m'
def db():
    c=sqlite3.connect(DB_PATH, timeout=30); c.execute('PRAGMA journal_mode=WAL')
    c.execute('''CREATE TABLE IF NOT EXISTS users(user_id INTEGER PRIMARY KEY,balance INTEGER NOT NULL DEFAULT 0,username TEXT,full_name TEXT,joined_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS deposits(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,amount INTEGER NOT NULL,method TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',created_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS service_requests(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,service TEXT NOT NULL,details TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'new',created_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
    cols={r[1] for r in c.execute('PRAGMA table_info(service_requests)')}
    if 'price' not in cols: c.execute('ALTER TABLE service_requests ADD COLUMN price INTEGER NOT NULL DEFAULT 0')
    if 'refunded' not in cols: c.execute('ALTER TABLE service_requests ADD COLUMN refunded INTEGER NOT NULL DEFAULT 0')
    for col in ('username','full_name','joined_at'):
        if col not in {r[1] for r in c.execute('PRAGMA table_info(users)')}: c.execute(f'ALTER TABLE users ADD COLUMN {col} TEXT')
    c.commit(); return c

def register(u):
    if not u:return
    with db() as c: c.execute('INSERT INTO users(user_id,username,full_name) VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET username=excluded.username,full_name=excluded.full_name',(u.id,u.username,u.full_name))
def balance(uid):
    with db() as c:
        c.execute('INSERT OR IGNORE INTO users(user_id,balance) VALUES(?,0)',(uid,)); return c.execute('SELECT balance FROM users WHERE user_id=?',(uid,)).fetchone()[0]
def admin(uid): return uid in ADMIN_IDS

def home_kb(uid):
    rows=[[InlineKeyboardButton('🤖 AI bilan suhbat',callback_data='ai')],[InlineKeyboardButton('🛍 Pullik xizmatlar',callback_data='services')],[InlineKeyboardButton('💳 Balansni to‘ldirish',callback_data='payment'),InlineKeyboardButton('💰 Balansim',callback_data='balance')],[InlineKeyboardButton('📣 SHOX SMM kanali',url=CHANNELS[0][1]),InlineKeyboardButton('ℹ️ Ma’lumot',callback_data='about')],[InlineKeyboardButton('✉️ Admin bilan bog‘lanish',url='tg://user?id=8391119320')]]
    if admin(uid): rows.insert(0,[InlineKeyboardButton('👑 Admin panel',callback_data='adm:home')])
    return InlineKeyboardMarkup(rows)
def sub_kb(): return InlineKeyboardMarkup([[InlineKeyboardButton(x[2]+' kanaliga obuna',url=x[1])] for x in CHANNELS]+[[InlineKeyboardButton('🔄 Obunani tekshirish',callback_data='subcheck')]])
async def subscribed(bot,uid):
    if admin(uid): return True
    for ch,_,_ in CHANNELS:
        try:
            m=await bot.get_chat_member(ch,uid)
            if m.status not in ('member','administrator','creator') and not getattr(m,'is_member',False): return False
        except Exception: logging.exception('Subscription check failed for %s',ch); return False
    return True
async def gate(update,ctx):
    u=update.effective_user
    if await subscribed(ctx.bot,u.id): return True
    msg='🔒 Botdan foydalanish uchun ikkala kanalga ham obuna bo‘ling, so‘ng tekshiring.'
    if update.callback_query: await update.callback_query.message.reply_text(msg,reply_markup=sub_kb())
    else: await update.effective_message.reply_text(msg,reply_markup=sub_kb())
    return False
async def start(update:Update,ctx:ContextTypes.DEFAULT_TYPE):
    register(update.effective_user); ctx.user_data.clear()
    if await gate(update,ctx): await update.message.reply_text('⚡ SHOX SMM AI ga xush kelibsiz!\n\nOddiy AI suhbati bepul. Faqat xizmat buyurtmasi berilganda balansdan pul yechiladi.',reply_markup=home_kb(update.effective_user.id))
async def ai_answer(prompt,history):
    if not GEMINI_API_KEY: return '⚠️ AI hozir sozlanmagan. Railway Variables bo‘limida GEMINI_API_KEY mavjudligini tekshiring.'
    contents=[]
    for role,text in history[-10:]: contents.append({'role':role,'parts':[{'text':text}]})
    contents.append({'role':'user','parts':[{'text':prompt}]})
    payload=json.dumps({'system_instruction':{'parts':[{'text':'Sen SHOX SMM ichidagi foydali, aniq va xavfsiz AI yordamchisan. Asosan o‘zbek tilida javob ber. Oddiy suhbat bepul.'}]},'contents':contents,'generationConfig':{'temperature':0.7,'maxOutputTokens':1800}}).encode()
    url=f'https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}'
    def request():
        req=urllib.request.Request(url,data=payload,headers={'Content-Type':'application/json'},method='POST')
        with urllib.request.urlopen(req,timeout=45) as r:return json.loads(r.read().decode())
    try:
        data=await asyncio.to_thread(request)
        return ''.join(p.get('text','') for p in data['candidates'][0]['content']['parts']).strip() or 'AI javob qaytarmadi.'
    except urllib.error.HTTPError as e:
        detail=e.read().decode(errors='ignore')[:500]
        logging.error('Gemini HTTP %s: %s',e.code,detail)
        return '⚠️ AI xizmatida vaqtinchalik xatolik. Keyinroq urinib ko‘ring.'
    except Exception: logging.exception('Gemini request failed'); return '⚠️ AI bilan bog‘lanishda xatolik. Keyinroq urinib ko‘ring.'
async def payment_text(update,ctx):
    step=ctx.user_data.get('pay_step'); msg=update.message
    if step=='amount':
        raw=(msg.text or '').replace(' ','').replace(',','')
        if not raw.isdigit() or int(raw)<1000: await msg.reply_text('Summani raqam bilan yuboring. Eng kam summa 1 000 so‘m.'); return True
        ctx.user_data['pay_amount']=int(raw); ctx.user_data['pay_step']='method'
        await msg.reply_text('To‘lov turini tanlang:',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('Uzcard',callback_data='method:uzcard'),InlineKeyboardButton('Humo',callback_data='method:humo')]])); return True
    if step=='receipt':
        if not msg.photo: await msg.reply_text('Chek rasmini yuboring.'); return True
        uid=update.effective_user.id; amount=ctx.user_data['pay_amount']; method=ctx.user_data['pay_method']
        with db() as c: cur=c.execute('INSERT INTO deposits(user_id,amount,method) VALUES(?,?,?)',(uid,amount,method)); dep=cur.lastrowid
        caption=f'🧾 Yangi to‘lov cheki #{dep}\nFoydalanuvchi: {update.effective_user.full_name}\nID: {uid}\nTuri: {method.upper()}\nSumma: {money(amount)}'
        kb=InlineKeyboardMarkup([[InlineKeyboardButton('✅ Tasdiqlash',callback_data=f'depok:{dep}'),InlineKeyboardButton('❌ Rad etish',callback_data=f'depno:{dep}')]])
        for aid in ADMIN_IDS:
            try: await ctx.bot.send_photo(aid,msg.photo[-1].file_id,caption=caption,reply_markup=kb)
            except Exception: logging.exception('Receipt delivery failed')
        ctx.user_data.clear(); await msg.reply_text('✅ Chek adminga yuborildi. Admin tekshirgach balansingiz to‘ldiriladi.',reply_markup=home_kb(uid)); return True
    return False
async def text_handler(update:Update,ctx:ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id; register(update.effective_user)
    if not await gate(update,ctx): return
    if await payment_text(update,ctx): return
    if admin(uid) and ctx.user_data.get('admin_step'):
        step=ctx.user_data['admin_step']; raw=(update.message.text or '').strip()
        if step=='balance_uid' and raw.isdigit():
            ctx.user_data['target_uid']=int(raw); ctx.user_data['admin_step']=None; await update.message.reply_text(f'Foydalanuvchi: {raw}\nAmalni tanlang:',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('➕ Balans qo‘shish',callback_data='adm:balop:add'),InlineKeyboardButton('➖ Balansdan ayirish',callback_data='adm:balop:sub')]])); return
        if step=='balance_amount' and raw.isdigit() and int(raw)>0:
            target=ctx.user_data['target_uid']; amount=int(raw); op=ctx.user_data.get('balance_op','add')
            with db() as c:
                c.execute('INSERT OR IGNORE INTO users(user_id,balance) VALUES(?,0)',(target,))
                if op=='add': c.execute('UPDATE users SET balance=balance+? WHERE user_id=?',(amount,target))
                else:
                    cur=c.execute('UPDATE users SET balance=balance-? WHERE user_id=? AND balance>=?',(amount,target,amount))
                    if cur.rowcount==0: await update.message.reply_text('Balansda yetarli mablag‘ yo‘q.'); return
            ctx.user_data.clear(); await update.message.reply_text(f'✅ Bajarildi. Yangi balans: {money(balance(target))}',reply_markup=admin_kb()); return
    if ctx.user_data.get('order_step'):
        step=ctx.user_data['order_step']; answers=ctx.user_data.setdefault('order_answers',[]); answers.append(update.message.text or '')
        if step<3:
            ctx.user_data['order_step']=step+1
            questions=['Loyiha yoki sahifangiz haqida yozing:','Qaysi platforma uchun kerak? (Instagram, Telegram va boshqalar)','Natija va qo‘shimcha talablaringizni yozing:']
            await update.message.reply_text(questions[step]); return
        key=ctx.user_data['service_key']; name,price,eta=SERVICES[key]
        details='\n'.join(f'{i+1}. {a}' for i,a in enumerate(answers))
        with db() as c:
            c.execute('BEGIN IMMEDIATE'); row=c.execute('SELECT balance FROM users WHERE user_id=?',(uid,)).fetchone(); bal=row[0] if row else 0
            if bal<price:
                ctx.user_data.clear(); await update.message.reply_text(f'❌ Balansingiz yetarli emas.\nNarx: {money(price)}\nBalans: {money(bal)}',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('💳 Balansni to‘ldirish',callback_data='payment')],[InlineKeyboardButton('Bosh menyu',callback_data='home')]])); return
            c.execute('UPDATE users SET balance=balance-? WHERE user_id=?',(price,uid))
            cur=c.execute('INSERT INTO service_requests(user_id,service,details,status,price,refunded) VALUES(?,?,?,\'new\',?,0)',(uid,name,details,price)); order_id=cur.lastrowid
        ctx.user_data.clear()
        await update.message.reply_text(f'✅ Buyurtma #{order_id} qabul qilindi.\nXizmat: {name}\nTo‘lov: {money(price)}\nQolgan balans: {money(balance(uid))}\n⏱ Taxminiy muddat: {eta}\n\nAdmin rad etsa, mablag‘ avtomatik qaytariladi.',reply_markup=home_kb(uid))
        for aid in ADMIN_IDS:
            try: await ctx.bot.send_message(aid,f'📦 Yangi buyurtma #{order_id}\n{ name } — {money(price)}\nUser ID: {uid}\n{details}',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('✅ Bajarildi',callback_data=f'orddone:{order_id}'),InlineKeyboardButton('❌ Rad etish va pulni qaytarish',callback_data=f'ordreject:{order_id}')]]))
            except Exception: logging.exception('Order notify failed')
        return
    if ctx.user_data.get('ai_mode'):
        history=ctx.user_data.setdefault('ai_history',[]); prompt=update.message.text or ''
        wait=await update.message.reply_text('🤖 Javob tayyorlanmoqda...')
        answer=await ai_answer(prompt,history); history.extend([('user',prompt),('model',answer)]); history[:]=history[-12:]
        await wait.edit_text(answer[:4000]); return
    await update.message.reply_text('Menyudan bo‘lim tanlang yoki bepul AI suhbatini boshlang.',reply_markup=home_kb(uid))

def admin_kb(): return InlineKeyboardMarkup([[InlineKeyboardButton('📊 Statistika',callback_data='adm:stats')],[InlineKeyboardButton('👥 Foydalanuvchilar',callback_data='adm:users')],[InlineKeyboardButton('💳 To‘lovlar tarixi',callback_data='adm:deposits')],[InlineKeyboardButton('📦 Buyurtmalar',callback_data='adm:orders')],[InlineKeyboardButton('💰 Balans o‘tkazish',callback_data='adm:balance')]])
async def admin_cmd(update,ctx):
    if not admin(update.effective_user.id): await update.message.reply_text('⛔ Ruxsat yo‘q.'); return
    await update.message.reply_text('👑 SHOX SMM ADMIN PANEL',reply_markup=admin_kb())
async def callback(update:Update,ctx:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer(); uid=q.from_user.id; d=q.data
    if d.startswith('adm:') and not admin(uid): await q.answer('Faqat adminlar uchun',show_alert=True); return
    if d=='subcheck':
        if await subscribed(ctx.bot,uid): await q.message.reply_text('✅ Obuna tasdiqlandi.',reply_markup=home_kb(uid))
        else: await q.answer('Ikkala kanalga obuna bo‘ling.',show_alert=True)
        return
    if not await gate(update,ctx): return
    if d=='home': ctx.user_data.clear(); await q.message.reply_text('⚡ SHOX SMM AI bosh menyusi',reply_markup=home_kb(uid))
    elif d=='ai': ctx.user_data['ai_mode']=True; ctx.user_data['ai_history']=[]; await q.message.reply_text('🤖 AI suhbat boshlandi. Savolingizni yuboring.\nSuhbatni tugatish uchun /menu yuboring.')
    elif d=='services':
        rows=[[InlineKeyboardButton(f'{n} — {money(p)}',callback_data=f'svc:{k}')] for k,(n,p,e) in SERVICES.items()]
        rows.append([InlineKeyboardButton('⬅️ Bosh menyu',callback_data='home')]); await q.message.reply_text('🛍 Pullik xizmatni tanlang:',reply_markup=InlineKeyboardMarkup(rows))
    elif d.startswith('svc:'):
        key=d.split(':',1)[1]
        if key not in SERVICES:return
        n,p,e=SERVICES[key]; ctx.user_data.update(service_key=key,order_step=1,order_answers=[])
        await q.message.reply_text(f'✅ {n}\n💳 Narxi: {money(p)}\n⏱ Muddat: {e}\n\nBuyurtmani rasmiylashtirish uchun 3 savolga javob bering.\n1. Loyiha yoki sahifangiz haqida yozing:')
    elif d=='payment': ctx.user_data['pay_step']='amount'; await q.message.reply_text('💳 Qancha mablag‘ kiritmoqchisiz? (kamida 1 000 so‘m)')
    elif d=='balance': await q.message.reply_text(f'💰 Joriy balans: {money(balance(uid))}',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('To‘ldirish',callback_data='payment')],[InlineKeyboardButton('Bosh menyu',callback_data='home')]]))
    elif d=='about': await q.message.reply_text('⚡ SHOX SMM AI\nOddiy AI suhbat bepul. Pullik xizmatlar faqat buyurtma yuborilganda balansdan yechiladi.\n👑 Shoxrux Islomov')
    elif d.startswith('method:'):
        method=d.split(':')[1]; card=UZCARD_NUMBER if method=='uzcard' else HUMO_NUMBER
        if not card: await q.message.reply_text('⚠️ Karta raqami Railway Variables’da sozlanmagan.'); return
        ctx.user_data.update(pay_method=method,pay_step='receipt'); await q.message.reply_text(f'💳 {method.upper()}\nKarta: {card}\nKarta egasi: {CARD_HOLDER}\nSumma: {money(ctx.user_data.get("pay_amount",0))}\n\nTo‘lovdan keyin chek rasmini yuboring.')
    elif d.startswith('depok:'):
        dep=int(d.split(':')[1])
        with db() as c:
            row=c.execute('SELECT user_id,amount,status FROM deposits WHERE id=?',(dep,)).fetchone()
            if not row or row[2]!='pending': await q.answer('Avval ko‘rib chiqilgan',show_alert=True); return
            c.execute("UPDATE deposits SET status='approved' WHERE id=?",(dep,)); c.execute('UPDATE users SET balance=balance+? WHERE user_id=?',(row[1],row[0]))
        await ctx.bot.send_message(row[0],f'✅ To‘lov tasdiqlandi. Balansingizga {money(row[1])} qo‘shildi.')
        await q.edit_message_caption((q.message.caption or '')+'\n\n✅ TASDIQLANDI',reply_markup=None)
    elif d.startswith('depno:'):
        dep=int(d.split(':')[1])
        with db() as c: row=c.execute('SELECT user_id,status FROM deposits WHERE id=?',(dep,)).fetchone()
        if not row or row[1]!='pending': await q.answer('Avval ko‘rib chiqilgan',show_alert=True); return
        kb=InlineKeyboardMarkup([[InlineKeyboardButton(v,callback_data=f'depr:{dep}:{k}')] for k,v in REASONS.items()]+[[InlineKeyboardButton('⬅️ Bekor',callback_data='adm:home')]])
        await q.message.reply_text(f'#{dep} rad etish sababini tanlang:',reply_markup=kb)
    elif d.startswith('depr:'):
        _,ds,reason=d.split(':'); dep=int(ds)
        with db() as c:
            row=c.execute('SELECT user_id,status FROM deposits WHERE id=?',(dep,)).fetchone()
            if not row or row[1]!='pending': await q.answer('Avval ko‘rib chiqilgan',show_alert=True); return
            c.execute("UPDATE deposits SET status='rejected' WHERE id=?",(dep,))
        await ctx.bot.send_message(row[0],f'❌ Chek rad etildi. Sabab: {REASONS.get(reason,"Noma’lum")}')
        await q.edit_message_reply_markup(None)
    elif d.startswith('orddone:') or d.startswith('ordreject:'):
        oid=int(d.split(':')[1]); reject=d.startswith('ordreject:')
        with db() as c:
            row=c.execute('SELECT user_id,service,price,status,refunded FROM service_requests WHERE id=?',(oid,)).fetchone()
            if not row or row[3]!='new': await q.answer('Buyurtma avval ko‘rib chiqilgan.',show_alert=True); return
            if reject:
                c.execute("UPDATE service_requests SET status='rejected',refunded=1 WHERE id=? AND status='new'",(oid,)); c.execute('UPDATE users SET balance=balance+? WHERE user_id=?',(row[2],row[0]))
            else: c.execute("UPDATE service_requests SET status='completed' WHERE id=? AND status='new'",(oid,))
        if reject: await ctx.bot.send_message(row[0],f'❌ #{oid} buyurtmangiz rad etildi. {money(row[2])} balansingizga qaytarildi.')
        else: await ctx.bot.send_message(row[0],f'✅ #{oid} buyurtmangiz bajarildi.')
        await q.edit_message_reply_markup(None)
    elif d.startswith('adm:'):
        if d=='adm:home': await q.message.reply_text('👑 Admin panel',reply_markup=admin_kb())
        elif d=='adm:stats':
            with db() as c:
                u=c.execute('SELECT COUNT(*) FROM users').fetchone()[0]; b=c.execute('SELECT COALESCE(SUM(balance),0) FROM users').fetchone()[0]; dep=c.execute("SELECT COUNT(*) FROM deposits WHERE status='pending'").fetchone()[0]; orders=c.execute("SELECT COUNT(*) FROM service_requests WHERE status='new'").fetchone()[0]
            await q.message.reply_text(f'📊 Statistika\nFoydalanuvchilar: {u}\nJami balans: {money(b)}\nKutilayotgan to‘lovlar: {dep}\nYangi buyurtmalar: {orders}',reply_markup=admin_kb())
        elif d=='adm:users':
            with db() as c: rows=c.execute('SELECT user_id,username,balance FROM users ORDER BY joined_at DESC LIMIT 30').fetchall()
            await q.message.reply_text('👥 Foydalanuvchilar\n'+'\n'.join(f'{r[0]} @{r[1] or "-"} — {money(r[2])}' for r in rows),reply_markup=admin_kb())
        elif d=='adm:deposits':
            with db() as c: rows=c.execute('SELECT id,user_id,amount,status FROM deposits ORDER BY id DESC LIMIT 20').fetchall()
            await q.message.reply_text('💳 To‘lovlar\n'+'\n'.join(f'#{r[0]} | {r[1]} | {money(r[2])} | {r[3]}' for r in rows),reply_markup=admin_kb())
        elif d=='adm:orders':
            with db() as c: rows=c.execute('SELECT id,user_id,service,price,status FROM service_requests ORDER BY id DESC LIMIT 20').fetchall()
            await q.message.reply_text('📦 Buyurtmalar\n'+'\n'.join(f'#{r[0]} | {r[2]} | {money(r[3])} | {r[4]} | ID {r[1]}' for r in rows),reply_markup=admin_kb())
        elif d=='adm:balance': ctx.user_data['admin_step']='balance_uid'; await q.message.reply_text('Balansini boshqarish uchun foydalanuvchi Telegram ID sini yuboring:')
        elif d.startswith('adm:balop:'): ctx.user_data['balance_op']=d.split(':')[-1]; ctx.user_data['admin_step']='balance_amount'; await q.message.reply_text('Summani yuboring:')
async def menu_cmd(update,ctx): ctx.user_data.clear(); await update.message.reply_text('Bosh menyu:',reply_markup=home_kb(update.effective_user.id))
async def main():
    if not BOT_TOKEN: raise RuntimeError('BOT_TOKEN Railway Variables ichida kiritilmagan.')
    db().close()
    app=Application.builder().token(BOT_TOKEN).connect_timeout(30).read_timeout(40).write_timeout(40).pool_timeout(30).build()
    app.add_handler(CommandHandler('start',start)); app.add_handler(CommandHandler('menu',menu_cmd)); app.add_handler(CommandHandler('admin',admin_cmd))
    app.add_handler(CallbackQueryHandler(callback)); app.add_handler(MessageHandler(filters.PHOTO,text_handler)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,text_handler))
    logging.info('SHOX SMM AI bot ishga tushmoqda...')
    await app.initialize(); await app.start(); await app.updater.start_polling(drop_pending_updates=True)
    try:
        while True: await asyncio.sleep(3600)
    finally:
        await app.updater.stop(); await app.stop(); await app.shutdown()
if __name__=='__main__': asyncio.run(main())
