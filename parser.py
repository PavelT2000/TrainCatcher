import random
import aiohttp
from bs4 import BeautifulSoup

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
]

async def check_train_availability(session, url, train_number):
    headers = {
        'User-Agent': random.choice(USER_AGENTS),
        'Accept-Language': 'ru-RU,ru;q=0.9'
    }

    try:
        async with session.get(url, headers=headers, timeout=15) as response:
            if response.status in [403, 429]:
                raise PermissionError(f"Ban detected: {response.status}")
            
            if response.status != 200:
                return {"status": "error", "message": f"Server status: {response.status}"}

            html = await response.text()
            soup = BeautifulSoup(html, 'html.parser')
            train_row = soup.find('div', {'class': 'sch-table__row', 'data-train-number': train_number})

            if not train_row:
                return {"status": "error", "message": f"поезд {train_number} не найден на этой странице"}

            no_info_div = train_row.find('div', class_='sch-table__no-info')
            if no_info_div and "Мест нет" in no_info_div.get_text():
                return {"status": "empty", "available": False}
            
            ticket_items = train_row.find_all('div', class_='sch-table__tickets-item')
            if ticket_items:
                details = [item.get_text(strip=True, separator=' ') for item in ticket_items]
                return {"status": "found", "available": True, "details": details}
            
            return {"status": "unknown", "message": "Unknown state"}

    except aiohttp.ClientError as e:
        return {"status": "error", "message": f"Network error: {str(e)}"}