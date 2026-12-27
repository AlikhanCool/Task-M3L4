from telebot import TeleBot, types
from telebot.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from config import DATABASE, token
from logic import DB_Manager

bot = TeleBot(token, parse_mode="HTML")
manager = DB_Manager(DATABASE)
hideBoard = types.ReplyKeyboardRemove()

cancel_button = "Отмена 🚫"

attributes_of_projects = {
    "Имя проекта": ["Введите новое имя проекта:", "project_name"],
    "Описание": ["Введите новое описание проекта:", "description"],
    "Ссылка": ["Введите новую ссылку на проект:", "url"],
    "Статус": ["Выберите новый статус проекта:", "status_id"],
}


def cancel_action(message):
    bot.send_message(
        message.chat.id,
        "Действие отменено. Введите /info, чтобы посмотреть команды.",
        reply_markup=hideBoard,
    )


def no_projects(message):
    bot.send_message(
        message.chat.id,
        "У тебя пока нет проектов.\nСоздай первый через /new_project.",
        reply_markup=hideBoard,
    )


def gen_inline_markup(rows):
    markup = InlineKeyboardMarkup()
    markup.row_width = 1
    for row in rows:
        markup.add(InlineKeyboardButton(str(row), callback_data=row))
    return markup


def gen_markup(rows):
    markup = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.row_width = 1
    for row in rows:
        markup.add(KeyboardButton(str(row)))
    markup.add(KeyboardButton(cancel_button))
    return markup


def info_project(message, user_id, project_name):
    rows = manager.get_project_info(user_id, project_name)
    if not rows:
        bot.send_message(
            message.chat.id,
            "Не удалось найти информацию о проекте.",
            reply_markup=hideBoard,
        )
        return

    info = rows[0]
    skills = manager.get_project_skills(project_name) or "Навыки пока не добавлены"
    description = info[1] if info[1] else "Не указано"
    url = info[2] if info[2] else "Не указана"

    text = (
        f"<b>{info[0]}</b>\n"
        f"------------------------------\n"
        f"Описание: {description}\n"
        f"Ссылка: {url}\n"
        f"Статус: {info[3]}\n"
        f"Навыки: {skills}"
    )
    bot.send_message(message.chat.id, text, reply_markup=hideBoard)


@bot.message_handler(commands=["start"])
def start_command(message):
    bot.send_message(
        message.chat.id,
        "Привет. Я бот-менеджер проектов.\n"
        "Храню ссылки, статусы и стек навыков в одном месте.",
        reply_markup=hideBoard,
    )
    info(message)


@bot.message_handler(commands=["info"])
def info(message):
    bot.send_message(
        message.chat.id,
        "Доступные команды:\n\n"
        "/start - запуск бота и приветствие\n"
        "/info - справка по всем командам\n"
        "/new_project - добавить новый проект\n"
        "/projects - список проектов с быстрым просмотром\n"
        "/skills - привязать навык к проекту\n"
        "/update_projects - изменить имя, описание, ссылку или статус\n"
        "/delete - удалить проект\n"
        "/stats - краткая статистика по статусам\n\n"
        "Совет: отправь название проекта сообщением, чтобы открыть его карточку.",
        reply_markup=hideBoard,
    )


@bot.message_handler(commands=["stats"])
def stats_command(message):
    user_id = message.from_user.id
    projects = manager.get_projects(user_id)
    if not projects:
        no_projects(message)
        return

    counts = {}
    for row in projects:
        status_id = row[5]
        counts[status_id] = counts.get(status_id, 0) + 1

    status_map = {manager.get_status_id(s[0]): s[0] for s in manager.get_statuses()}
    lines = [f"Всего проектов: <b>{len(projects)}</b>\n"]
    for status_id, cnt in counts.items():
        name = status_map.get(status_id, f"ID {status_id}")
        lines.append(f"{name}: <b>{cnt}</b>")

    bot.send_message(message.chat.id, "\n".join(lines), reply_markup=hideBoard)


@bot.message_handler(commands=["new_project"])
def addtask_command(message):
    bot.send_message(
        message.chat.id,
        "Введи название проекта:",
        reply_markup=hideBoard,
    )
    bot.register_next_step_handler(message, name_project)


def name_project(message):
    user_id = message.from_user.id
    data = [user_id, message.text.strip()]
    bot.send_message(message.chat.id, "Введи ссылку на проект:")
    bot.register_next_step_handler(message, link_project, data=data)


def link_project(message, data):
    data.append(message.text.strip())
    statuses = [x[0] for x in manager.get_statuses()]
    bot.send_message(
        message.chat.id,
        "Выбери текущий статус проекта:",
        reply_markup=gen_markup(statuses),
    )
    bot.register_next_step_handler(
        message, callback_project, data=data, statuses=statuses
    )


def callback_project(message, data, statuses):
    if message.text == cancel_button:
        cancel_action(message)
        return

    status = message.text
    status_id = manager.get_status_id(status)
    if status_id is None or status not in statuses:
        bot.send_message(
            message.chat.id,
            "Статус не распознан. Выбери вариант из клавиатуры:",
            reply_markup=gen_markup(statuses),
        )
        bot.register_next_step_handler(
            message, callback_project, data=data, statuses=statuses
        )
        return

    data.append(status_id)
    manager.insert_project([tuple(data)])
    bot.send_message(
        message.chat.id,
        f"Проект <b>{data[1]}</b> сохранен.",
        reply_markup=hideBoard,
    )


@bot.message_handler(commands=["skills"])
def skill_handler(message):
    user_id = message.from_user.id
    projects = manager.get_projects(user_id)
    if not projects:
        no_projects(message)
        return

    project_names = [x[2] for x in projects]
    bot.send_message(
        message.chat.id,
        "Выбери проект для добавления навыка:",
        reply_markup=gen_markup(project_names),
    )
    bot.register_next_step_handler(message, skill_project, projects=project_names)


def skill_project(message, projects):
    if message.text == cancel_button:
        cancel_action(message)
        return

    project_name = message.text
    if project_name not in projects:
        bot.send_message(
            message.chat.id,
            "Такого проекта нет. Выбери из списка:",
            reply_markup=gen_markup(projects),
        )
        bot.register_next_step_handler(message, skill_project, projects=projects)
        return

    skills = [x[1] for x in manager.get_skills()]
    bot.send_message(
        message.chat.id,
        "Выбери навык:",
        reply_markup=gen_markup(skills),
    )
    bot.register_next_step_handler(
        message, set_skill, project_name=project_name, skills=skills
    )


def set_skill(message, project_name, skills):
    if message.text == cancel_button:
        cancel_action(message)
        return

    skill = message.text
    if skill not in skills:
        bot.send_message(
            message.chat.id,
            "Навык не из списка. Попробуй еще раз:",
            reply_markup=gen_markup(skills),
        )
        bot.register_next_step_handler(
            message, set_skill, project_name=project_name, skills=skills
        )
        return

    manager.insert_skill(message.from_user.id, project_name, skill)
    bot.send_message(
        message.chat.id,
        f"Навык <b>{skill}</b> добавлен к проекту <b>{project_name}</b>.",
        reply_markup=hideBoard,
    )


@bot.message_handler(commands=["projects"])
def get_projects(message):
    user_id = message.from_user.id
    projects = manager.get_projects(user_id)
    if not projects:
        no_projects(message)
        return

    text = "\n\n".join(
        [f"<b>{x[2]}</b>\nСсылка: {x[4] or 'без ссылки'}" for x in projects]
    )
    bot.send_message(
        message.chat.id,
        text,
        reply_markup=gen_inline_markup([x[2] for x in projects]),
    )


@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    bot.answer_callback_query(call.id)
    info_project(call.message, call.from_user.id, call.data)


@bot.message_handler(commands=["delete"])
def delete_handler(message):
    user_id = message.from_user.id
    projects = manager.get_projects(user_id)
    if not projects:
        no_projects(message)
        return

    project_names = [x[2] for x in projects]
    bot.send_message(
        message.chat.id,
        "Выбери проект для удаления:",
        reply_markup=gen_markup(project_names),
    )
    bot.register_next_step_handler(message, delete_project, projects=project_names)


def delete_project(message, projects):
    if message.text == cancel_button:
        cancel_action(message)
        return

    project = message.text
    if project not in projects:
        bot.send_message(
            message.chat.id,
            "Такого проекта нет. Выбери из списка:",
            reply_markup=gen_markup(projects),
        )
        bot.register_next_step_handler(message, delete_project, projects=projects)
        return

    user_id = message.from_user.id
    project_id = manager.get_project_id(project, user_id)
    manager.delete_project(user_id, project_id)
    bot.send_message(
        message.chat.id,
        f"Проект <b>{project}</b> удален.",
        reply_markup=hideBoard,
    )


@bot.message_handler(commands=["update_projects"])
def update_project(message):
    user_id = message.from_user.id
    projects = manager.get_projects(user_id)
    if not projects:
        no_projects(message)
        return

    project_names = [x[2] for x in projects]
    bot.send_message(
        message.chat.id,
        "Выбери проект для изменения:",
        reply_markup=gen_markup(project_names),
    )
    bot.register_next_step_handler(message, update_project_step_2, projects=project_names)


def update_project_step_2(message, projects):
    if message.text == cancel_button:
        cancel_action(message)
        return

    project_name = message.text
    if project_name not in projects:
        bot.send_message(
            message.chat.id,
            "Такого проекта нет. Выбери из списка:",
            reply_markup=gen_markup(projects),
        )
        bot.register_next_step_handler(message, update_project_step_2, projects=projects)
        return

    bot.send_message(
        message.chat.id,
        "Выбери поле для обновления:",
        reply_markup=gen_markup(list(attributes_of_projects.keys())),
    )
    bot.register_next_step_handler(
        message, update_project_step_3, project_name=project_name
    )


def update_project_step_3(message, project_name):
    if message.text == cancel_button:
        cancel_action(message)
        return

    attribute = message.text
    if attribute not in attributes_of_projects:
        bot.send_message(
            message.chat.id,
            "Неизвестное поле. Попробуй еще раз:",
            reply_markup=gen_markup(list(attributes_of_projects.keys())),
        )
        bot.register_next_step_handler(
            message, update_project_step_3, project_name=project_name
        )
        return

    prompt, column = attributes_of_projects[attribute]
    reply_markup = hideBoard
    if column == "status_id":
        statuses = [x[0] for x in manager.get_statuses()]
        reply_markup = gen_markup(statuses)

    bot.send_message(message.chat.id, prompt, reply_markup=reply_markup)
    bot.register_next_step_handler(
        message, update_project_step_4, project_name=project_name, attribute=column
    )


def update_project_step_4(message, project_name, attribute):
    if message.text == cancel_button:
        cancel_action(message)
        return

    update_info = message.text.strip()
    if attribute == "status_id":
        statuses = [x[0] for x in manager.get_statuses()]
        if update_info not in statuses:
            bot.send_message(
                message.chat.id,
                "Неверный статус. Выбери из списка:",
                reply_markup=gen_markup(statuses),
            )
            bot.register_next_step_handler(
                message,
                update_project_step_4,
                project_name=project_name,
                attribute=attribute,
            )
            return
        update_info = manager.get_status_id(update_info)

    user_id = message.from_user.id
    manager.update_projects(attribute, (update_info, project_name, user_id))
    bot.send_message(
        message.chat.id,
        "Готово. Изменения сохранены.",
        reply_markup=hideBoard,
    )


@bot.message_handler(func=lambda message: True)
def text_handler(message):
    user_id = message.from_user.id
    projects = [x[2] for x in manager.get_projects(user_id)]
    if message.text in projects:
        info_project(message, user_id, message.text)
        return

    bot.reply_to(message, "Не узнал проект. Нужна помощь?")
    info(message)


if __name__ == "__main__":
    bot.infinity_polling()