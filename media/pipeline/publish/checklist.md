## Чеклист публикации (вручную)



1. Правка Малика — обязательна

2. Дзен — эмоциональная/разборная версия

3. VC.ru — метод / экспертная версия (авторский профиль)

4. Сайт — опорная версия + ссылка на встречу, если уместно

5. Т—Ж — если текст подходит под их формат (иначе отложить)

6. Везде якорь: Малик Хубиев · Тренировки для обретения свободы · «Верни себе себя»

7. После публикации: ссылки сохранить в `media/runs/YYYY-MM-DD/published.json`



Pinterest (API):

1. В консоли приложения добавить Redirect URI: `http://localhost:8765/callback`

2. Один раз: `python -m pipeline.publish.pinterest auth` (из папки `media/`)

3. `python -m pipeline.publish.pinterest boards` → id доски в `media/.env`

4. Публикация пина: `python -m pipeline.publish.pinterest pin --title ... --description ... --link ... --image-url ...`

5. **Trial:** пины через API видны только тебе. Для публичной выдачи пока пости вручную или жди Standard.



Не постить: Telegram, Reddit, woman.ru.

