from dotenv import load_dotenv

# agents-cli і сервер читають .env самі, а прямий запуск pytest цього не робить.
load_dotenv()
