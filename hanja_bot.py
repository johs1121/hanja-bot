import random
import re
import telegram
from telegram.ext import Application, CommandHandler, MessageHandler, filters
import schedule
import time
import json
import os
import asyncio
import logging
from datetime import datetime

# 로깅 설정
logging.basicConfig(
    level=logging.WARNING,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("hanja_bot.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logging.getLogger('telegram').setLevel(logging.WARNING)

# 설정값
TELEGRAM_BOT_TOKEN = "7054196621:AAHAHvHoMGkgCYcN7VUxtrxITLxIfsxJKS0"
TELEGRAM_CHAT_IDS = ["-4730825207"]
ALLOWED_USER_IDS = [7634835815]
CHAR_FILE = r"C:\PythonProjects\Nathan_study\Chinese_Character.txt"
HANJA_QUIZ_FILE = r"C:\PythonProjects\Nathan_study\daily_hanja_quiz.txt"
MESSAGE_IDS_FILE = "message_ids.json"

# 데이터 저장/로드
def save_data(data, filename):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def load_data(filename):
    try:
        if os.path.exists(filename):
            with open(filename, "r", encoding="utf-8") as f:
                return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logger.error(f"파일 로드 실패: {filename}, 오류: {e}")
    return {}

# 한자 데이터 로드
def load_hanja():
    hanja_list = []
    try:
        with open(CHAR_FILE, "r", encoding="utf-8-sig") as f:
            lines = f.readlines()
        for i, line in enumerate(lines, 1):
            line = line.strip()
            if not line:
                logger.warning(f"빈 줄 발견: {i}번째 줄")
                continue
            match = re.match(r'^(\d+)(.*)(\S)$', line)
            if not match:
                logger.error(f"형식 오류: {i}번째 줄, 내용: {line}")
                continue
            id_num, meaning, hanja = match.groups()
            try:
                id_value = int(id_num)
                if id_value != i:
                    logger.warning(f"ID 불일치: {i}번째 줄, 예상 ID: {i}, 실제 ID: {id_num}")
            except ValueError:
                logger.error(f"ID 형식이 잘못됨: {i}번째 줄, ID: {id_num}")
                continue
            if not meaning:
                logger.warning(f"뜻이 비어 있음: {i}번째 줄, 내용: {line}")
                continue
            hanja_list.append({"id": id_num, "meaning": meaning, "hanja": hanja})
    except Exception as e:
        logger.error(f"한자 파일 로드 실패: {CHAR_FILE}, 오류: {e}")
        raise
    logger.info(f"로드된 한자 수: {len(hanja_list)}")
    if hanja_list:
        logger.info(f"마지막 두 한자: {hanja_list[-2:]}")
    else:
        logger.warning("한자 리스트가 비어 있음")
    if len(hanja_list) < 10:
        logger.warning(f"한자 파일에 예상보다 적은 한자: {len(hanja_list)}개, 최소 10개 예상")
    return hanja_list

# 한자 전송
async def send_hanja():
    hanja_list = load_hanja()
    if len(hanja_list) < 10:
        for chat_id in TELEGRAM_CHAT_IDS:
            await bot.send_message(chat_id=chat_id, text="한자 데이터가 부족합니다. 최소 10개 필요합니다.")
        logger.error(f"한자 데이터 부족: {len(hanja_list)}개, 최소 10개 필요")
        return

    last_two = hanja_list[-2:]
    remaining = hanja_list[:-2]
    if len(remaining) < 8:
        for chat_id in TELEGRAM_CHAT_IDS:
            await bot.send_message(chat_id=chat_id, text="랜덤 선택을 위한 한자 데이터가 부족합니다.")
        logger.error(f"랜덤 선택을 위한 한자 부족: {len(remaining)}개, 최소 8개 필요")
        return
    selected = random.sample(remaining, 8) + last_two

    logger.info(f"선택된 한자: {json.dumps([{'hanja': h['hanja'], 'meaning': h['meaning'], 'id': h['id']} for h in selected], ensure_ascii=False)}")

    message = "오늘 외울 한자 10개:\n\n"
    for i, h in enumerate(selected, 1):
        message += f"{i}. {h['hanja']} - {h['meaning']} (ID: {h['id']})\n"

    for chat_id in TELEGRAM_CHAT_IDS:
        msg = await bot.send_message(chat_id=chat_id, text=message)
        save_data({"hanja_message_id": msg.message_id, "selected_hanja": selected}, MESSAGE_IDS_FILE)
    logger.info("한자 전송 완료")

# 한자 메시지 삭제
async def delete_hanja():
    message_ids = load_data(MESSAGE_IDS_FILE)
    if "hanja_message_id" in message_ids:
        for chat_id in TELEGRAM_CHAT_IDS:
            try:
                await bot.delete_message(chat_id=chat_id, message_id=message_ids["hanja_message_id"])
            except:
                pass
        save_data({"selected_hanja": message_ids.get("selected_hanja", []), "hanja_message_id": None}, MESSAGE_IDS_FILE)
    logger.info("한자 메시지 확인 완료")

# 한자 퀴즈 전송 및 저장
async def send_hanja_quiz():
    message_ids = load_data(MESSAGE_IDS_FILE)
    selected = message_ids.get("selected_hanja", [])
    
    if len(selected) != 10:
        hanja_list = load_hanja()
        if len(hanja_list) < 10:
            for chat_id in TELEGRAM_CHAT_IDS:
                await bot.send_message(chat_id=chat_id, text="한자 데이터가 부족합니다.")
            return
        last_two = hanja_list[-2:]
        remaining = hanja_list[:-2]
        selected = random.sample(remaining, 8) + last_two
    
    random.shuffle(selected)
    
    message = "오늘 한자 퀴즈 (종이에 작성하세요):\n\n"
    for i, h in enumerate(selected, 1):
        message += f"{i}. {h['meaning']}\n"
    
    for chat_id in TELEGRAM_CHAT_IDS:
        await bot.send_message(chat_id=chat_id, text=message)
    
    with open(HANJA_QUIZ_FILE, "w", encoding="utf-16") as f:
        for i, h in enumerate(selected, 1):
            f.write(f"{i}\t{h['meaning']}\t{h['hanja']}\n")
    
    save_data({}, MESSAGE_IDS_FILE)
    logger.info("한자 퀴즈 전송 및 저장 완료")

# 시작 명령
async def start(update, context):
    await update.message.reply_text("한자 퀴즈 봇이 실행 중입니다. '/hanja'로 새 한자 퀴즈를 받으세요.")

# 한자 퀴즈 요청 처리
async def handle_hanja(update, context):
    await send_hanja()
    logger.info("한자 퀴즈 전송 완료")

# 텔레그램 핸들러
bot = telegram.Bot(token=TELEGRAM_BOT_TOKEN)
app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("hanja", handle_hanja))
app.add_handler(MessageHandler(filters.Regex('한자'), handle_hanja))

# 스케줄링 설정
def schedule_tasks(loop):
    times = ["06:00", "07:00", "08:00"]
    for day in ["monday", "tuesday", "wednesday", "thursday", "friday"]:
        getattr(schedule.every(), day).at(times[0]).do(lambda: loop.create_task(send_hanja()))
        getattr(schedule.every(), day).at(times[1]).do(lambda: loop.create_task(delete_hanja()))
        getattr(schedule.every(), day).at(times[2]).do(lambda: loop.create_task(send_hanja_quiz()))
    logger.info(f"스케줄링 설정 완료: {times}")

# 봇 실행
async def start_bot_async():
    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    logger.info("Polling 시작")
    
    loop = asyncio.get_event_loop()
    schedule_tasks(loop)
    
    while True:
        schedule.run_pending()
        await asyncio.sleep(1)

def start_bot():
    asyncio.run(start_bot_async())

if __name__ == "__main__":
    start_bot()