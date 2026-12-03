import asyncio, logging, os, uuid, fcntl, html, re
from pathlib import Path
import aiohttp
from aiogram import Bot,Dispatcher,F
from aiogram.filters import CommandStart,Command
from aiogram.types import Message,CallbackQuery,InlineKeyboardMarkup,InlineKeyboardButton
from dotenv import load_dotenv
ROOT=Path(__file__).resolve().parent; load_dotenv(ROOT/'Token.env')
TOKEN=os.getenv('BOT_TOKEN','').strip(); OWNER_ID=int(os.getenv('OWNER_ID','0') or 0); ADMIN_IDS={int(x.strip()) for x in os.getenv('ADMIN_IDS','').split(',') if x.strip()}
API=os.getenv('API_URL',os.getenv('SITE_URL','')).rstrip('/'); SECRET=os.getenv('ADMIN_SECRET','')
SUPPORT=os.getenv('SUPPORT_USERNAME','HazardSell').lstrip('@'); SBP=os.getenv('SBER_PHONE','8-921-576-47-27'); RECIPIENT=os.getenv('SBER_RECIPIENT','Рамазан.Ш')
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
TOKEN_VALID=bool(re.fullmatch(r'\d{5,15}:[A-Za-z0-9_-]{20,}',TOKEN))
bot=Bot(TOKEN if TOKEN_VALID else '123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi'); dp=Dispatcher(); http_timeout=aiohttp.ClientTimeout(total=35)
def admin(uid): return uid in ADMIN_IDS
def menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text='🛍  КАТАЛОГ ТОВАРОВ',callback_data='catalog')],
        [InlineKeyboardButton(text='👤  МОЙ ПРОФИЛЬ',callback_data='profile'),
         InlineKeyboardButton(text='🔗  ПРИВЯЗАТЬ САЙТ',callback_data='link_help')],
        [InlineKeyboardButton(text='💬  НАПИСАТЬ В ПОДДЕРЖКУ',callback_data='support_start')],
        [InlineKeyboardButton(text='🌐  ОТКРЫТЬ САЙТ',url=API)]
    ])

SUPPORT_WAITING=set()
ADMIN_REPLY_TO={}
def section(title, body=''):
    return f'┏ <b>{title}</b>\n┣━━━━━━━━━━━━━━━━━━\n{body}\n┗ <i>HAZARD STUDIO</i>'
async def api(method,path,**kwargs):
    headers=kwargs.pop('headers',{}); headers['X-Admin-Token']=SECRET
    async with aiohttp.ClientSession(timeout=http_timeout) as s:
        async with s.request(method,API+path,headers=headers,**kwargs) as r:
            data=await r.json(content_type=None)
            if r.status>=400: raise RuntimeError(data.get('detail','Ошибка сервера'))
            return data
async def notify_admins(text,reply_markup=None):
    results=await asyncio.gather(*(bot.send_message(x,text,reply_markup=reply_markup,parse_mode='HTML') for x in ADMIN_IDS),return_exceptions=True)
    if all(isinstance(x,Exception) for x in results): logging.error('Не удалось отправить сообщение администраторам: %s',results)
async def show_catalog(message):
    products=await api('GET','/api/products',headers={})
    if not products:
        await message.answer(section('КАТАЛОГ','Пока товаров нет. Загляни позже ✨'),parse_mode='HTML')
        return
    for p in products:
        name=html.escape(str(p.get('name','Товар')))
        desc=html.escape(str(p.get('description') or ''))
        body=f'📦 <b>{name}</b>\n'
        if desc: body+=f'📝 {desc}\n'
        body+=f"\n💳 Стоимость: <b>{p['price']} ₽</b>\n⚡ Доступ после проверки оплаты"
        kb=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"🛒 Купить · {p['price']} ₽",callback_data=f"buy:{p['id']}")]])
        await message.answer(section('ЦИФРОВОЙ ТОВАР',body),reply_markup=kb,parse_mode='HTML')
@dp.message(CommandStart())
async def start(m:Message):
    SUPPORT_WAITING.discard(m.from_user.id)
    await m.answer(
        '⚡ <b>HAZARD STUDIO</b> ⚡\n'
        '━━━━━━━━━━━━━━━━━━━━\n'
        'Добро пожаловать в цифровое пространство проекта.\n\n'
        '🛍 <b>Каталог</b> — выбирай материалы и оформляй заказ.\n'
        '👤 <b>Профиль</b> — привяжи Telegram и смотри свои покупки.\n'
        '💬 <b>Поддержка</b> — напиши менеджеру прямо здесь, в боте.\n'
        '━━━━━━━━━━━━━━━━━━━━\n'
        '<i>Выбери действие ниже:</i>',
        reply_markup=menu(),parse_mode='HTML')
@dp.message(Command('support'))
async def support_command(m:Message):
    SUPPORT_WAITING.add(m.from_user.id)
    await m.answer('💬 <b>Поддержка HAZARD STUDIO</b>\n\nНапиши сообщение одним или несколькими сообщениями. Я передам его администрации прямо сюда.\n\nДля выхода отправь /cancel.',parse_mode='HTML')

@dp.callback_query(F.data=='support_start')
async def support_start(c:CallbackQuery):
    SUPPORT_WAITING.add(c.from_user.id)
    await c.message.answer('💬 <b>Ты подключён к поддержке.</b>\n\nОпиши вопрос следующим сообщением. Ответ менеджера придёт сюда же.\n\nОтмена: /cancel',parse_mode='HTML')
    await c.answer('Поддержка открыта')

@dp.message(Command('cancel'))
async def cancel_support(m:Message):
    SUPPORT_WAITING.discard(m.from_user.id)
    ADMIN_REPLY_TO.pop(m.from_user.id,None)
    await m.answer('Действие отменено. Чтобы вернуться в меню, отправь /start.')

@dp.callback_query(F.data.startswith('support_reply:'))
async def support_reply(c:CallbackQuery):
    if not admin(c.from_user.id):
        await c.answer('Нет доступа',show_alert=True); return
    try: uid=int(c.data.split(':',1)[1])
    except ValueError:
        await c.answer('Неверный пользователь',show_alert=True); return
    ADMIN_REPLY_TO[c.from_user.id]=uid
    await c.message.reply('✍️ <b>Режим ответа</b>\nОтправь следующим сообщением текст или файл для пользователя. Для отмены /cancel.',parse_mode='HTML')
    await c.answer('Ожидаю ответ')

@dp.message(Command('link'))
async def link(m:Message):
    data=await api('POST','/api/bot/link-code',json={'user_id':m.from_user.id})
    await m.answer(f"🔗 Ваш код привязки: <code>{data['code']}</code>\n\nОткройте сайт {API}, вставьте код в разделе «Привязать Telegram». Код действует 10 минут.",parse_mode='HTML')
@dp.callback_query(F.data=='profile')
async def profile(c:CallbackQuery):
    await c.message.answer('👤 <b>ТВОЙ ПРОФИЛЬ</b>\n\nЧтобы связать сайт с Telegram, отправь /link. После привязки покупки будут доступны в разделе «Мои покупки».',parse_mode='HTML')
    await c.answer()
@dp.callback_query(F.data=='link_help')
async def link_help(c:CallbackQuery):
    await c.message.answer('Для привязки аккаунта отправьте команду /link. Бот выдаст одноразовый код для сайта.')
    await c.answer()
@dp.callback_query(F.data=='catalog')
async def catalog(c:CallbackQuery):
    try: await show_catalog(c.message)
    except Exception: await c.message.answer('Не удалось загрузить каталог. Попробуйте немного позже.')
    await c.answer()
@dp.callback_query(F.data.startswith('buy:'))
async def buy(c:CallbackQuery):
    try:
        pid=int(c.data.split(':')[1]); p=await api('GET','/api/products',headers={}); p=next(x for x in p if x['id']==pid)
        order=await api('POST','/api/order',json={'user_id':c.from_user.id,'product_id':pid,'username':c.from_user.username or ''},headers={})
        kb=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='📤 Отправить чек',callback_data=f"receipt_help:{order['order_id']}")],[InlineKeyboardButton(text='↩️ Каталог',callback_data='catalog')]])
        await c.message.answer(f"🧾 <b>Заказ {order['order_id']}</b>\nТовар: <b>{p['name']}</b>\nСумма: <b>{order['price']} ₽</b>\n\nПереведите сумму через Сбербанк:\nБанк: Сбербанк\nНомер: <code>{SBP}</code>\nПолучатель: <b>{RECIPIENT}</b>\n\nПосле перевода нажмите «Отправить чек» и пришлите фото или PDF. Доступ выдаётся только после ручной проверки поступления денег.",reply_markup=kb,parse_mode='HTML')
    except Exception: await c.message.answer('Не удалось оформить заказ. Попробуйте ещё раз или обратитесь в поддержку.')
    await c.answer()
@dp.callback_query(F.data.startswith('receipt_help:'))
async def receipt_help(c:CallbackQuery):
    oid=c.data.split(':',1)[1]
    PENDING_RECEIPTS[c.from_user.id]=oid
    await c.message.answer('Отправьте фото или PDF-квитанцию об оплате следующим сообщением.')
    await c.answer()
@dp.message(Command('receipt'))
async def receipt_command(m:Message):
    parts=(m.text or '').split()
    if len(parts)!=2: await m.answer('Формат: /receipt НОМЕР_ЗАКАЗА'); return
    oid=parts[1].strip()
    # Store pending order per user in bot process; order ownership is verified by API.
    PENDING_RECEIPTS[m.from_user.id]=oid
    await m.answer('Теперь отправьте фото или PDF-чек следующим сообщением.')
PENDING_RECEIPTS={}
@dp.message(F.photo|F.document)
async def receipt_upload(m:Message):
    if m.from_user.id in ADMIN_REPLY_TO and admin(m.from_user.id):
        target=ADMIN_REPLY_TO.pop(m.from_user.id)
        try:
            await bot.copy_message(target,m.chat.id,m.message_id)
            await m.answer('✅ Ответ с файлом отправлен пользователю.')
        except Exception:
            logging.exception('Не удалось отправить файл поддержки')
            await m.answer('❌ Не удалось отправить файл пользователю.')
        return
    if m.from_user.id in SUPPORT_WAITING:
        await forward_support(m); return
    oid=PENDING_RECEIPTS.get(m.from_user.id)
    if not oid: await m.answer('Сначала выберите заказ и нажмите «Отправить чек».'); return
    f=m.photo[-1] if m.photo else m.document
    if m.document and m.document.mime_type not in ('application/pdf',) and not (m.document.mime_type or '').startswith('image/'):
        await m.answer('Можно отправить только изображение или PDF.'); return
    try:
        tgfile=await bot.get_file(f.file_id); data=await bot.download_file(tgfile.file_path)
        raw=data.read(); filename=(m.document.file_name if m.document else 'receipt.jpg') or 'receipt.jpg'
        form=aiohttp.FormData(); form.add_field('user_id',str(m.from_user.id)); form.add_field('file',raw,filename=filename,content_type=(m.document.mime_type if m.document else 'image/jpeg'))
        async with aiohttp.ClientSession(timeout=http_timeout) as s:
            async with s.post(f'{API}/api/order/{oid}/receipt',data=form,headers={'X-Admin-Token':SECRET}) as r:
                result=await r.json(content_type=None)
                if r.status>=400: raise RuntimeError(result.get('detail','Не удалось загрузить чек'))
        PENDING_RECEIPTS.pop(m.from_user.id,None)
        kb=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='✅ Подтвердить оплату',callback_data=f'approve:{oid}')],[InlineKeyboardButton(text='❌ Отклонить',callback_data=f'reject:{oid}')]])
        username=f"@{m.from_user.username}" if m.from_user.username else 'не указан'
        caption=f'🧾 <b>Чек на проверку</b>\nЗаказ: <code>{oid}</code>\nПользователь: {username}\nTelegram ID: <code>{m.from_user.id}</code>'
        async def send_to_admin(aid):
            if m.photo: return await bot.send_photo(aid,m.photo[-1].file_id,caption=caption,reply_markup=kb,parse_mode='HTML')
            return await bot.send_document(aid,m.document.file_id,caption=caption,reply_markup=kb,parse_mode='HTML')
        results=await asyncio.gather(*(send_to_admin(aid) for aid in ADMIN_IDS),return_exceptions=True)
        if all(isinstance(x,Exception) for x in results): raise RuntimeError('delivery failed')
        await m.answer('✅ Чек отправлен администраторам. Они проверят поступление денег и сообщат результат.')
    except Exception: await m.answer('Не удалось отправить чек. Попробуйте ещё раз или обратитесь в поддержку.')
async def review(c:CallbackQuery,action:str):
    if not admin(c.from_user.id): await c.answer('Нет доступа',show_alert=True); return
    oid=c.data.split(':',1)[1]
    try:
        result=await api('POST',f'/api/admin/orders/{oid}/review',json={'action':action,'admin_id':c.from_user.id})
        if result.get('already_processed') or result.get('status') != ('approved' if action=='approve' else 'rejected'):
            await c.answer('Этот заказ уже обработан.',show_alert=True); return
        uid=result.get('user_id')
        try:
            if action=='approve': await bot.send_message(uid,'🎉 <b>Оплата подтверждена!</b>\n\nДоступ к покупке открыт. Открой сайт, привяжи Telegram через /link и перейди в профиль.\n\nЕсли нужна помощь — нажми «Поддержка» в меню.',parse_mode='HTML')
            else: await bot.send_message(uid,'❌ <b>Оплата не подтверждена.</b>\n\nПроверь реквизиты и отправленный чек. Если считаешь, что произошла ошибка, напиши нам через кнопку «Поддержка» в меню.',parse_mode='HTML')
        except Exception:
            logging.exception('Не удалось уведомить покупателя после обработки заявки')
        try: await c.message.edit_caption((c.message.caption or '')+('\n\n✅ Оплата подтверждена, доступ выдан.' if action=='approve' else '\n\n❌ Заявка отклонена.'))
        except Exception: logging.exception('Не удалось обновить карточку чека в админ-чате')
        await c.answer('Готово')
    except Exception as e: await c.answer(f'Ошибка: {e}',show_alert=True)
@dp.callback_query(F.data.startswith('approve:'))
async def approve(c:CallbackQuery): await review(c,'approve')
@dp.callback_query(F.data.startswith('reject:'))
async def reject(c:CallbackQuery): await review(c,'reject')
@dp.message(Command('grant'))
async def grant(m:Message):
    if not OWNER_ID or m.from_user.id!=OWNER_ID:
        await m.answer('Эту команду может использовать только владелец проекта.')
        return
    p=(m.text or '').split()
    if len(p)<3: await m.answer('Формат: /grant TELEGRAM_ID PRODUCT_ID'); return
    try:
        await api('POST','/api/admin/grant',json={'user_id':int(p[1]),'product_id':int(p[2]),'permanent':True,'days':0},headers={'X-Owner-ID':str(OWNER_ID)})
        await bot.send_message(int(p[1]),'🎁 Вам открыт бессрочный доступ к товару! Откройте сайт и привяжите аккаунт через кнопку в боте.')
        await m.answer('Бессрочный доступ выдан.')
    except Exception: await m.answer('Не удалось выполнить действие. Проверьте данные и попробуйте ещё раз.')

async def forward_support(m:Message):
    uid=m.from_user.id
    if uid not in SUPPORT_WAITING: return False
    text_note=html.escape(m.text or m.caption or '📎 Пользователь отправил вложение.')
    username=f'@{m.from_user.username}' if m.from_user.username else 'без username'
    caption=(f'💬 <b>НОВОЕ ОБРАЩЕНИЕ В ПОДДЕРЖКУ</b>\n'
             f'👤 {html.escape(m.from_user.full_name)} ({html.escape(username)})\n'
             f'🆔 <code>{uid}</code>\n'
             f'━━━━━━━━━━━━━━━━━━\n{text_note}')
    kb=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='↩️ Ответить пользователю',callback_data=f'support_reply:{uid}')]])
    sent=0
    for aid in ADMIN_IDS:
        try:
            await bot.send_message(aid,caption,parse_mode='HTML')
            await bot.copy_message(aid,m.chat.id,m.message_id,reply_markup=kb)
            sent+=1
        except Exception:
            logging.exception('Не удалось передать обращение администратору %s',aid)
    if sent:
        await m.answer('✅ Сообщение передано менеджеру. Ответ придёт сюда же.\n\nМожешь отправить ещё сообщение или /cancel для выхода.')
    else:
        await m.answer('⚠️ Сейчас не удалось связаться с менеджером. Попробуй позже.')
    return True

@dp.message()
async def support_text_router(m:Message):
    uid=m.from_user.id
    if uid in ADMIN_REPLY_TO and admin(uid):
        target=ADMIN_REPLY_TO.pop(uid)
        try:
            await bot.copy_message(target,m.chat.id,m.message_id)
            await m.answer('✅ Ответ отправлен пользователю.')
        except Exception:
            logging.exception('Не удалось отправить ответ поддержки')
            await m.answer('❌ Не удалось отправить сообщение. Возможно, пользователь заблокировал бота.')
        return
    if uid in SUPPORT_WAITING:
        await forward_support(m)

async def main():
    if not TOKEN_VALID: raise RuntimeError('Заполните BOT_TOKEN в Token.env')
    if not ADMIN_IDS: raise RuntimeError('Заполните ADMIN_IDS в Token.env')
    if not API.startswith('http') or not SECRET or SECRET=='CHANGE_ME': raise RuntimeError('Заполните API_URL и ADMIN_SECRET в Token.env')
    lock_path=ROOT/'bot.polling.lock'; lock=open(lock_path,'w')
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: logging.error('Другой процесс уже запустил polling'); return
    await dp.start_polling(bot,close_bot_session=False)
if __name__=='__main__': asyncio.run(main())
