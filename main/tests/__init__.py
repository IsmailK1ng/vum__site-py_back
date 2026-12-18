"""
Тесты не ходят в интернет.

Заявка в BotService уходит в amoCRM и Telegram фоновым потоком через requests.
Без этой заглушки запуск тестов с рабочим .env слал настоящие уведомления
и мог создать в amoCRM фейковые сделки. Патч не снимается намеренно:
поток может дожить до конца тест-сьюта.
"""
import requests


def _no_network(self, method, url, *args, **kwargs):
    raise requests.exceptions.ConnectionError(f'Сеть в тестах отключена: {method} {url}')


requests.sessions.Session.request = _no_network
