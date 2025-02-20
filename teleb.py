import telebot
import psycopg2
import time
import threading

# Настройки бота
API_TOKEN = '8062912990:AAGNky8Z2HbMopUy-nWoIhIX-rU6sPPXXzY'
bot = telebot.TeleBot(API_TOKEN)

# Настройки базы данных
DB_HOST = 'localhost'
DB_NAME = 'postgres'
DB_USER = 'postgres'
DB_PASSWORD = '12345'
DB_PORT = '5432'

# Подключение к базе данных
try:
    conn = psycopg2.connect(
        host=DB_HOST,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        port=DB_PORT
    )
    cursor = conn.cursor()
    print("Соединение с базой данных установлено.")
except Exception as e:
    print(f"Ошибка подключения к базе данных: {e}")
    exit()

# Создание таблиц для отзывов, заказов и администраторов
cursor.execute("""
CREATE TABLE IF NOT EXISTS feedback (
    id SERIAL PRIMARY KEY,
    student_name TEXT,
    feedback_text TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")
cursor.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    student_id INTEGER,
    order_details TEXT,
    estimated_delivery_time TEXT,
    status TEXT,
    price DECIMAL(10, 2),  
    FOREIGN KEY (student_id) REFERENCES students(id)
)
""")
cursor.execute("""
CREATE TABLE IF NOT EXISTS admins (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT UNIQUE
)
""")
conn.commit()

# Словарь для хранения статусов заказов
order_statuses = {}
cart = {}

# Команда /start
@bot.message_handler(commands=['start'])
def send_welcome(message):
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    start_button = telebot.types.KeyboardButton("👤 Войти")
    register_button = telebot.types.KeyboardButton("📝 Начать регистрацию")
    contacts_button = telebot.types.KeyboardButton("📞 Контакты")
    wifi_button = telebot.types.KeyboardButton("📶 Wi-Fi")
    feedback_button = telebot.types.KeyboardButton("📝 О нас")
    markup.add(start_button, register_button, contacts_button, wifi_button, feedback_button)
    bot.send_message(message.chat.id, "🎉 Добро пожаловать! Выберите действие:", reply_markup=markup)

# Команда для отображения "📝 О нас"
@bot.message_handler(func=lambda message: message.text == "📝 О нас")
def show_feedback(message):
    cursor.execute("SELECT feedback_text FROM feedback")
    feedbacks = cursor.fetchall()
    if feedbacks:
        response = "Отзывы:\n"
        for feedback in feedbacks:
            response += f"- {feedback[0]}\n"
        bot.send_message(message.chat.id, response)
    else:
        bot.send_message(message.chat.id, "Нет отзывов для отображения.")

# Команда для отображения Wi-Fi
@bot.message_handler(func=lambda message: message.text == "📶 Wi-Fi")
def send_wifi_info(message):
    wifi_info = "Wi-Fi для пользователей: Wi-Fi Guest\nПароль: aitu2022!"
    bot.send_message(message.chat.id, wifi_info)

# Функция для очистки чата
def clear_chat(message):
    chat_id = message.chat.id
    try:
        # Указываем количество сообщений для удаления
        message_count = 100  # Настройте это значение по необходимости

        for message_id in range(message.message_id, message.message_id - message_count, -1):
            try:
                bot.delete_message(chat_id, message_id)
            except Exception:
                # Игнорируем ошибки при удалении
                pass

        bot.send_message(chat_id, "✅ Чат очищен (удалены последние сообщения).")
    except Exception as e:
        bot.send_message(chat_id, f"❌ Ошибка при очистке чата: {e}")

# Команда /help
@bot.message_handler(commands=['help'])
def send_help(message):
    help_text = "❓ Помощь:\n" \
                "/start - Запустить бота\n" \
                "/clear - Очистить чат\n" \
                "/help - Показать это сообщение\n" \
                "Используйте кнопки для быстрого доступа к функциям."
    bot.send_message(message.chat.id, help_text)

# Команда сброса пароля
@bot.message_handler(commands=['reset'])
def reset_password(message):
    bot.send_message(message.chat.id, "Вы хотите сбросить пароль? Пожалуйста, введите ваше имя.")
    bot.register_next_step_handler(message, verify_name_for_reset)

# Проверка имени для сброса пароля
def verify_name_for_reset(message):
    name = message.text.strip()
    if not name:
        bot.send_message(message.chat.id, "Имя не может быть пустым. Попробуйте ещё раз.")
        return bot.register_next_step_handler(message, verify_name_for_reset)

    # Проверка, существует ли имя в базе данных
    try:
        cursor.execute("SELECT phone FROM students WHERE name = %s", (name,))
        user = cursor.fetchone()
        if user:
            # Если имя найдено, запрашиваем номер телефона для подтверждения
            bot.send_message(message.chat.id, "Введите ваш номер телефона для подтверждения.")
            bot.register_next_step_handler(message, verify_phone_for_reset, name)
        else:
            bot.send_message(message.chat.id, "Такое имя не найдено в базе данных. Пожалуйста, убедитесь, что вы ввели правильное имя.")
    except Exception as e:
        bot.send_message(message.chat.id, f"Произошла ошибка при проверке имени: {e}")

# Проверка номера телефона для сброса пароля
def verify_phone_for_reset(message, name):
    phone = message.text.strip()
    try:
        cursor.execute("SELECT phone FROM students WHERE name = %s", (name,))
        user = cursor.fetchone()
        if user and user[0] == phone:
            # Если номер телефона совпадает, предложим ввести новый пароль
            bot.send_message(message.chat.id, "Номер телефона подтверждён. Пожалуйста, введите новый пароль.")
            bot.register_next_step_handler(message, get_new_password, name)
        else:
            bot.send_message(message.chat.id, "Номер телефона не совпадает с нашим записанным. Пожалуйста, попробуйте снова.")
            bot.register_next_step_handler(message, verify_phone_for_reset, name)
    except Exception as e:
        bot.send_message(message.chat.id, f"Ошибка при проверке номера телефона: {e}")

# Получение нового пароля
def get_new_password(message, name):
    new_password = message.text.strip()
    if len(new_password) < 6:
        bot.send_message(message.chat.id, "Пароль должен быть не менее 6 символов. Попробуйте ещё раз.")
        return bot.register_next_step_handler(message, get_new_password, name)

    # Обновление пароля в базе данных
    try:
        cursor.execute("UPDATE students SET password = %s WHERE name = %s", (new_password, name))
        conn.commit()
        bot.send_message(message.chat.id, "Ваш пароль был успешно обновлен!")
    except Exception as e:
        bot.send_message(message.chat.id, f"Ошибка при обновлении пароля: {e}")

# Команда /clear
@bot.message_handler(commands=['clear'])
def handle_clear_chat(message):
    clear_chat(message)

# Админ панель
@bot.message_handler(commands=['adminpanel'])
def admin_panel(message):
    if len(message.text.split()) == 2 and message.text.split()[1] == '123456789':
        cursor.execute("SELECT * FROM admins WHERE telegram_id = %s", (message.chat.id,))
        admin = cursor.fetchone()
        if admin:
            bot.send_message(message.chat.id, "✅ Вы вошли в админ панель! Выберите действие:", reply_markup=admin_menu())
        else:
            bot.send_message(message.chat.id, "❌ У вас нет прав администратора.")
    else:
        bot.send_message(message.chat.id, "❌ Неправильный пароль.")

def admin_menu():
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    view_orders_button = telebot.types.KeyboardButton("📦 Просмотреть заказы")
    manage_feedback_button = telebot.types.KeyboardButton("💬 Управление отзывами")
    manage_admins_button = telebot.types.KeyboardButton("👤 Управление админами")
    update_order_status_button = telebot.types.KeyboardButton("🔄 Изменить статус заказа")
    send_message_to_client_button = telebot.types.KeyboardButton("✉️ Отправить сообщение клиенту")
    view_students_button = telebot.types.KeyboardButton("🎓 Просмотреть студентов")
    accounting_button = telebot.types.KeyboardButton("💰 Бухгалтер")
    back_button_admin = telebot.types.KeyboardButton("Назад")
    markup.add(view_orders_button, manage_feedback_button, manage_admins_button, update_order_status_button, send_message_to_client_button, view_students_button, accounting_button, back_button_admin)
    return markup

@bot.message_handler(func=lambda message: message.text == "💰 Бухгалтер")
def accounting(message):
    cursor.execute("SELECT SUM(price) FROM orders")
    total_sum = cursor.fetchone()[0]
    if total_sum is not None:
        bot.send_message(message.chat.id, f"💰 Общая сумма заказов: {total_sum} тенге.")
    else:
        bot.send_message(message.chat.id, "❌ Нет заказов для подсчета.")

@bot.message_handler(func=lambda message: message.text == "📦 Просмотреть заказы")
def view_orders(message):
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    all_orders_button = telebot.types.KeyboardButton("📋 Все заказы")
    in_progress_orders_button = telebot.types.KeyboardButton("⏳ Заказы в обработке")
    closed_orders_button = telebot.types.KeyboardButton("✅ Закрытые заказы")
    delete_orders_button = telebot.types.KeyboardButton("🗑️ Удалить заказы")
    clear_orders_button = telebot.types.KeyboardButton("🧹 Очистить все заказы")
    back_button_admin = telebot.types.KeyboardButton("Назад")
    markup.add(all_orders_button, in_progress_orders_button, closed_orders_button, delete_orders_button, clear_orders_button, back_button_admin)
    bot.send_message(message.chat.id, "📦 Выберите действие:", reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == "📋 Все заказы")
def all_orders(message):
    cursor.execute("SELECT * FROM orders")
    orders = cursor.fetchall()
    if orders:
        orders_message = "📦 Все заказы:\n"
        for order in orders:
            orders_message += f"ID: {order[0]}, Студент ID: {order[1]}, Детали: {order[2]}, Статус: {order[4]}\n"
        bot.send_message(message.chat.id, orders_message)
    else:
        bot.send_message(message.chat.id, "❌ Нет заказов для отображения.")

@bot.message_handler(func=lambda message: message.text == "⏳ Заказы в обработке")
def in_progress_orders(message):
    cursor.execute("SELECT * FROM orders WHERE status = 'В обработке'")
    orders = cursor.fetchall()
    if orders:
        orders_message = "⏳ Заказы в обработке:\n"
        for order in orders:
            orders_message += f"ID: {order[0]}, Студент ID: {order[1]}, Детали: {order[2]}, Статус: {order[4]}\n"
        bot.send_message(message.chat.id, orders_message)
    else:
        bot.send_message(message.chat.id, "❌ Нет заказов в обработке.")

@bot.message_handler(func=lambda message: message.text == "✅ Закрытые заказы")
def closed_orders(message):
    cursor.execute("SELECT * FROM orders WHERE status = 'Закрыто'")
    orders = cursor.fetchall()
    if orders:
        orders_message = "✅ Закрытые заказы:\n"
        for order in orders:
            orders_message += f"ID: {order[0]}, Студент ID: {order[1]}, Детали: {order[2]}, Статус: {order[4]}\n"
        bot.send_message(message.chat.id, orders_message)
    else:
        bot.send_message(message.chat.id, "❌ Нет закрытых заказов для отображения.")

@bot.message_handler(func=lambda message: message.text == "🗑️ Удалить заказы")
def delete_orders(message):
    bot.send_message(message.chat.id, "Введите ID заказа для удаления:")
    bot.register_next_step_handler(message, remove_order)

def remove_order(message):
    order_id = message.text.strip()
    try:
        cursor.execute("DELETE FROM orders WHERE id = %s", (order_id,))
        conn.commit()
        bot.send_message(message.chat.id, "✅ Заказ успешно удалён.")
    except Exception as e:
        conn.rollback()
        bot.send_message(message.chat.id, f"❌ Ошибка при удалении заказа: {e}")

@bot.message_handler(func=lambda message: message.text == "🧹 Очистить все заказы")
def clear_orders(message):
    try:
        cursor.execute("DELETE FROM orders")
        conn.commit()
        bot.send_message(message.chat.id, "✅ Все заказы успешно очищены.")
    except Exception as e:
        conn.rollback()
        bot.send_message(message.chat.id, f"❌ Ошибка при очистке заказов: {e}")

@bot.message_handler(func=lambda message: message.text == "🔄 Изменить статус заказа")
def update_order_status(message):
    try:
        query = """
        SELECT orders.id, students.name, orders.order_details, orders.status
        FROM orders
        JOIN students ON orders.student_id = students.id
        """
        cursor.execute(query)
        orders = cursor.fetchall()

        if not orders:
            bot.send_message(message.chat.id, "❌ Заказы отсутствуют.")
            return

        markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True)
        for order in orders:
            markup.add(f"ID заказа: {order[0]}, Имя клиента: {order[1]}, Детали: {order[2]}, Статус: {order[3]}\n")
        markup.add("🔙 Назад")
        bot.send_message(message.chat.id, "Выберите заказ для изменения статуса:", reply_markup=markup)
        bot.register_next_step_handler(message, change_order_status)
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка при загрузке заказов: {e}")
        print(f"[Ошибка] {e}")

def change_order_status(message):
    if message.text == "Назад":
        # Возвращаем в меню админа
        admin_menu(message)
        return
    try:
        order_id = message.text.split(",")[0].split(":")[1].strip()
        markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True)
        markup.add("Готова", "В процессе", "Закрыто", "✍️ Ввести статус вручную", "Назад")
        bot.send_message(message.chat.id, "Выберите новый статус заказа или введите вручную:", reply_markup=markup)
        bot.register_next_step_handler(message, save_order_status, order_id)  # Передаем order_id
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка при выборе заказа: {e}")
        print(f"[Ошибка] {e}")

def save_order_status(message, order_id):
    if message.text == "Назад":
        update_order_status(message)
        return

    new_status = message.text.strip()
    if new_status == "✍️ Ввести статус вручную":
        bot.send_message(message.chat.id, "Введите новый статус заказа:")
        bot.register_next_step_handler(message, save_order_status_manual, order_id)
    else:
        try:
            cursor.execute("UPDATE orders SET status = %s WHERE id = %s", (new_status, order_id))
            conn.commit()
            bot.send_message(message.chat.id, "✅ Статус заказа успешно изменён.")

            # Уведомление клиенту
            cursor.execute("SELECT student_id, order_details FROM orders WHERE id = %s", (order_id,))
            order_info = cursor.fetchone()
            if not order_info:
                bot.send_message(message.chat.id, "❌ Не удалось найти информацию о заказе.")
                return

            student_id = order_info[0]
            order_details = order_info[1]

            cursor.execute("SELECT chat_id FROM students WHERE id = %s", (student_id,))
            client_chat_id = cursor.fetchone()
            if not client_chat_id:
                bot.send_message(message.chat.id, "❌ Не удалось найти чат клиента.")
                return

            bot.send_message(client_chat_id[0], f"📢 Ваш статус заказа с ID {order_id} был изменён на: {new_status}. Детали заказа: {order_details}.")
        except Exception as e:
            conn.rollback()
            bot.send_message(message.chat.id, f"❌ Ошибка при изменении статуса заказа: {e}")
            print(f"[Ошибка] {e}")

def save_order_status_manual(message, order_id):
    if message.text == "Назад":
        update_order_status(message)
        return

    new_status = message.text.strip()
    try:
        cursor.execute("UPDATE orders SET status = %s WHERE id = %s", (new_status, order_id))
        conn.commit()
        bot.send_message(message.chat.id, "✅ Статус заказа успешно изменён.")

        # Уведомление клиенту
        cursor.execute("SELECT student_id, order_details FROM orders WHERE id = %s", (order_id,))
        order_info = cursor.fetchone()
        if not order_info:
            bot.send_message(message.chat.id, "❌ Не удалось найти информацию о заказе.")
            return

        student_id = order_info[0]
        order_details = order_info[1]

        cursor.execute("SELECT chat_id FROM students WHERE id = %s", (student_id,))
        client_chat_id = cursor.fetchone()
        if not client_chat_id:
            bot.send_message(message.chat.id, "❌ Не удалось найти чат клиента.")
            return

        bot.send_message(client_chat_id[0], f"📢 Ваш статус заказа с ID {order_id} был изменён на: {new_status}. Детали заказа: {order_details}.")
    except Exception as e:
        conn.rollback()
        bot.send_message(message.chat.id, f"❌ Ошибка при изменении статуса заказа: {e}")
        print(f"[Ошибка] {e}")

@bot.message_handler(func=lambda message: message.text == "✉️ Отправить сообщение клиенту")
def send_message_to_client(message):
    cursor.execute("SELECT id, name FROM students")
    students = cursor.fetchall()
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    for student in students:
        student_button = telebot.types.KeyboardButton(f"{student[1]} (ID: {student[0]})")
        markup.add(student_button)
    back_button_admin = telebot.types.KeyboardButton("Назад")
    markup.add(back_button_admin)
    bot.send_message(message.chat.id, "Выберите студента для отправки сообщения:", reply_markup=markup)

@bot.message_handler(func=lambda message: message.text.endswith(")"))
def get_client_id(message):
    student_id = message.text.split(" (ID: ")[1][:-1]
    bot.send_message(message.chat.id, "Введите сообщение для клиента:")
    bot.register_next_step_handler(message, send_message, student_id)

def send_message(message, student_id):
    client_message = message.text.strip()
    try:
        cursor.execute("SELECT chat_id FROM students WHERE id = %s", (student_id,))
        client_chat_id = cursor.fetchone()[0]
        bot.send_message(client_chat_id, client_message)
        bot.send_message(message.chat.id, "✅ Сообщение успешно отправлено клиенту.")
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка при отправке сообщения: {e}")

@bot.message_handler(func=lambda message: message.text == "💬 Управление отзывами")
def manage_feedback(message):
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    show_feedback_button = telebot.types.KeyboardButton("👁️ Показать отзывы")
    delete_feedback_button = telebot.types.KeyboardButton("🗑️ Удалить отзыв")
    back_button_admin = telebot.types.KeyboardButton("Назад")
    markup.add(show_feedback_button, delete_feedback_button, back_button_admin)
    bot.send_message(message.chat.id, "📋 Выберите действие:", reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == "🗑️ Удалить отзыв")
def delete_feedback(message):
    bot.send_message(message.chat.id, "Введите ID отзыва для удаления:")
    bot.register_next_step_handler(message, remove_feedback)

def remove_feedback(message):
    feedback_id = message.text.strip()
    try:
        cursor.execute("DELETE FROM feedback WHERE id = %s", (feedback_id,))
        conn.commit()
        bot.send_message(message.chat.id, "✅ Отзыв успешно удалён.")
    except Exception as e:
        conn.rollback()
        bot.send_message(message.chat.id, f"❌ Ошибка при удалении отзыва: {e}")

@bot.message_handler(func=lambda message: message.text == "👤 Управление админами")
def manage_admins(message):
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    add_admin_button = telebot.types.KeyboardButton("➕ Добавить админа")
    remove_admin_button = telebot.types.KeyboardButton("➖ Удалить админа")
    back_button_admin = telebot.types.KeyboardButton("Назад")
    markup.add(add_admin_button, remove_admin_button, back_button_admin)
    bot.send_message(message.chat.id, "👥 Выберите действие:", reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == "➕ Добавить админа")
def add_admin(message):
    bot.send_message(message.chat.id, "Введите Telegram ID нового администратора:")
    bot.register_next_step_handler(message, save_new_admin)

def save_new_admin(message):
    telegram_id = message.text.strip()
    try:
        cursor.execute("INSERT INTO admins (telegram_id) VALUES (%s)", (telegram_id,))
        conn.commit()
        bot.send_message(message.chat.id, "✅ Админ успешно добавлен.")
    except psycopg2.IntegrityError:
        conn.rollback()
        bot.send_message(message.chat.id, "❌ Этот админ уже существует.")
    except Exception as e:
        conn.rollback()
        bot.send_message(message.chat.id, f"❌ Ошибка при добавлении админа: {e}")

@bot.message_handler(func=lambda message: message.text == "➖ Удалить админа")
def remove_admin(message):
    bot.send_message(message.chat.id, "Введите Telegram ID админа для удаления:")
    bot.register_next_step_handler(message, delete_admin)

def delete_admin(message):
    telegram_id = message.text.strip()
    try:
        cursor.execute("DELETE FROM admins WHERE telegram_id = %s", (telegram_id,))
        conn.commit()
        bot.send_message(message.chat.id, "✅ Админ успешно удалён.")
    except Exception as e:
        conn.rollback()
        bot.send_message(message.chat.id, f"❌ Ошибка при удалении администратора: {e}")

@bot.message_handler(func=lambda message: message.text == "🎓 Просмотреть студентов")
def view_students(message):
    cursor.execute("SELECT * FROM students")
    students = cursor.fetchall()
    if students:
        students_message = "🎓 Все студенты:\n\n"
        for student in students:
            students_message += (
                f"ID: {student[0]}\n"
                f"Имя: {student[1]}\n"
                f"Номер: {student[2]}\n"
                f"Пароль: {student[3]}\n"
                f"Чат ID: {student[4]}\n"
                "------------------------\n"
            )
        bot.send_message(message.chat.id, students_message)
    else:
        bot.send_message(message.chat.id, "❌ Нет студентов для отображения.")

@bot.message_handler(func=lambda message: message.text == "Назад")
def back_button_admin(message):
    bot.send_message(message.chat.id, "Выберите действие:", reply_markup=admin_menu())

# Корзина
@bot.message_handler(func=lambda message: message.text == "🛒 Корзина")
def view_cart(message):
    student_id = get_student_id(message.chat.id)
    if student_id in cart and cart[student_id]:
        cart_items = "\n".join(f"{i+1}. {item['name']} x{item['quantity']} - {calculate_item_price(item['name']) * item['quantity']} ₸" for i, item in enumerate(cart[student_id]))
        total_price = calculate_total_price(cart[student_id])
        markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
        clear_cart_button = telebot.types.KeyboardButton("🗑️ Очистить корзину")
        checkout_button = telebot.types.KeyboardButton("✅ Оформить заказ")
        back_button = telebot.types.KeyboardButton("🔙 Назад")
        markup.add(clear_cart_button, checkout_button, back_button)
        bot.send_message(message.chat.id, f"🛍️ Ваши товары в корзине:\n{cart_items}\n\n💰 Общая сумма: {total_price} ₸", reply_markup=markup)
    else:
        bot.send_message(message.chat.id, "🛒 Ваша корзина пуста.")

# Очистка корзины
@bot.message_handler(func=lambda message: message.text == "🗑️ Очистить корзину")
def clear_cart(message):
    student_id = get_student_id(message.chat.id)
    if student_id in cart:
        del cart[student_id]
        bot.send_message(message.chat.id, "🗑️ Ваша корзина очищена.")
    else:
        bot.send_message(message.chat.id, "🛒 Ваша корзина пуста.")

@bot.message_handler(func=lambda message: message.text == "✅ Оформить заказ")
def checkout(message):
    student_id = get_student_id(message.chat.id)
    if student_id in cart and cart[student_id]:
        order_details = ", ".join(f"{item['name']} x{item['quantity']}" for item in cart[student_id])
        estimated_delivery_time = "15 минут"
        total_price = calculate_total_price(cart[student_id])

        cursor.execute("SELECT name FROM students WHERE id = %s", (student_id,))
        student_name = cursor.fetchone()

        if not student_name:
            bot.send_message(message.chat.id, "❌ Ошибка: имя студента не найдено в базе данных.")
            return

        student_name = student_name[0]

        try:
            cursor.execute(
                "INSERT INTO orders (student_id, order_details, estimated_delivery_time, status, name, price) VALUES (%s, %s, %s, %s, %s,%s)",
                (student_id, order_details, estimated_delivery_time, "В обработке", student_name, total_price)
            )
            conn.commit()
            bot.send_message(message.chat.id, f"✅ Ваш заказ оформлен! Ожидайте, примерное время самовывоза: {estimated_delivery_time}\n\n🛍️ Заказанные товары:\n{order_details}\n💰 Общая сумма: {total_price} ₸")
            del cart[student_id]
        except Exception as e:
            conn.rollback()
            bot.send_message(message.chat.id, f"❌ Ошибка при оформлении заказа: {e}")
    else:
        bot.send_message(message.chat.id, "🛒 Ваша корзина пуста.")

def calculate_item_price(item_name):
    prices = {
        "☕ Эспрессо": 600,
        "☕ Капучино": 1000,
        "☕ Латте": 1200,
        "☕ Американо": 800,
        "☕ Мокко": 1100,
        "🍹 Фраппе": 1300,
        "🍃 Зелёный чай": 600,
        "🍂 Чёрный чай с бергамотом": 700,
        "🌿 Иван-чай": 900,
        "🍋 Чай с лимоном": 800,
        "🥟 Бауырсаки": 700,
        "🥧 Самса с мясом": 800,
        "🍯 Чак-чак": 1000,
        "🥟 Пирожки с картошкой": 900
    }
    return prices.get(item_name, 0)

def calculate_total_price(cart_items):
    return sum(calculate_item_price(item['name']) * item['quantity'] for item in cart_items)

# Кнопка Назад
@bot.message_handler(func=lambda message: message.text == "🔙 Назад")
def back_button(message):
    show_menu(message.chat.id)

# Контакты
@bot.message_handler(func=lambda message: message.text == "📞 Контакты")
def send_contacts(message):
    contacts_info = (
        "📞 Номер телефона: 87073804075\n"
        "🌐 Сайт: [mokkocoffeeshop](http://mokkocoffeeshop)\n"
        "✉️ Почта: mokkocoffeeshop@gmail.com\n"
        "🏢 Адрес: ул. Примерная, 123"
    )
    bot.send_message(message.chat.id, contacts_info, parse_mode='Markdown')

# Отзывы
@bot.message_handler(func=lambda message: message.text == "💬 Отзывы")
def send_feedback(message):
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    show_feedback_button = telebot.types.KeyboardButton("👁️ Показать отзывы")
    write_feedback_button = telebot.types.KeyboardButton("✍️ Написать отзыв")
    back_button = telebot.types.KeyboardButton("🔙 Назад")
    markup.add(show_feedback_button, write_feedback_button, back_button)
    bot.send_message(message.chat.id, "📋 Выберите действие:", reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == "👁️ Показать отзывы")
def show_feedback(message):
    cursor.execute("SELECT feedback_text FROM feedback")
    feedbacks = cursor.fetchall()
    if feedbacks:
        feedback_message = "💬 Отзывы:\n"   
        for feedback in feedbacks:
            feedback_message += f"- {feedback[0]}\n"
        bot.send_message(message.chat.id, feedback_message)
    else:
        bot.send_message(message.chat.id, "❌ Нет отзывов для отображения.")

@bot.message_handler(func=lambda message: message.text == "✍️ Написать отзыв")
def request_feedback(message):
    bot.send_message(message.chat.id, "💬 Оставьте ваш отзыв:")
    bot.register_next_step_handler(message, save_feedback)

def save_feedback(message):
    feedback_text = message.text.strip()
    student_name = get_student_name(message.chat.id)
    try:
        cursor.execute(
            "INSERT INTO feedback (student_name, feedback_text) VALUES (%s, %s)",
            (student_name, feedback_text)
        )
        conn.commit()
        bot.send_message(message.chat.id, "✅ Ваш отзыв принят! Спасибо за ваше мнение.")
    except Exception as e:
        conn.rollback()
        bot.send_message(message.chat.id, f"❌ Ошибка при сохранении отзыва: {e}")

# Вход для существующего студента
@bot.message_handler(func=lambda message: message.text == "👤 Войти")
def login_student(message):
    bot.send_message(message.chat.id, "Введите ваше имя.")
    bot.register_next_step_handler(message, login_password)

def login_password(message):
    name = message.text.strip()
    bot.send_message(message.chat.id, "Введите ваш пароль.")
    bot.register_next_step_handler(message, verify_login, name)

def verify_login(message, name):
    password = message.text.strip()
    cursor.execute("SELECT * FROM students WHERE name = %s AND password = %s", (name, password))
    student = cursor.fetchone()
    if student:
        bot.send_message(message.chat.id, "✅ Вы успешно вошли в систему!")
        show_menu(message.chat.id)
    else:
        bot.send_message(message.chat.id, "❌ Неверное имя или пароль. Попробуйте снова.")
        send_welcome(message)

# Регистрация нового студента
@bot.message_handler(func=lambda message: message.text == "📝 Начать регистрацию")
def register_student(message):
    bot.send_message(message.chat.id, "Введите ваше имя.")
    bot.register_next_step_handler(message, register_phone)

def register_phone(message):
    name = message.text.strip()
    if not name:
        bot.send_message(message.chat.id, "❌ Имя не может быть пустым. Попробуйте ещё раз.")
        return bot.register_next_step_handler(message, register_phone)
    bot.send_message(message.chat.id, "Введите ваш номер телефона в формате +77471630809 или 77471630809.")
    bot.register_next_step_handler(message, register_password, name)

def register_password(message, name):
    phone = message.text.strip()
    if not (phone.startswith('+') and phone[1:].isdigit()) and not phone.isdigit():
        bot.send_message(message.chat.id, "❌ Некорректный номер телефона. Пожалуйста, введите номер в правильном формате.")
        return bot.register_next_step_handler(message, register_password, name)
    bot.send_message(message.chat.id, "Введите ваш пароль для защиты аккаунта.")
    bot.register_next_step_handler(message, save_student, name, phone)

def save_student(message, name, phone):
    password = message.text.strip()
    if len(password) < 6:
        bot.send_message(message.chat.id, "❌ Пароль должен быть не менее 6 символов. Попробуйте ещё раз.")
        return bot.register_next_step_handler(message, save_student, name, phone)
    try:
        cursor.execute(
            "INSERT INTO students (name, phone, password, chat_id) VALUES (%s, %s, %s, %s)",
            (name, phone, password, message.chat.id)
        )
        conn.commit()
        bot.send_message(message.chat.id, "✅ Регистрация успешно завершена! Добро пожаловать.")
        show_menu(message.chat.id)
    except psycopg2.IntegrityError:
        conn.rollback()
        bot.send_message(message.chat.id, "❌ Этот номер телефона уже зарегистрирован.")
    except Exception as e:
        conn.rollback()
        bot.send_message(message.chat.id, f"❌ Ошибка при регистрации: {e}")

# Показ меню
def show_menu(chat_id):
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    coffee_button = telebot.types.KeyboardButton("☕ Кофе")
    tea_button = telebot.types.KeyboardButton("🍵 Чай")
    snacks_button = telebot.types.KeyboardButton("🍴 Закуски")
    order_status_button = telebot.types.KeyboardButton("📦 Статус заказа")
    contacts_button = telebot.types.KeyboardButton("📞 Контакты")
    feedback_button = telebot.types.KeyboardButton("💬 Отзывы")
    cart_button = telebot.types.KeyboardButton("🛒 Корзина")
    markup.add(coffee_button, tea_button, snacks_button, order_status_button, contacts_button, feedback_button, cart_button)
    bot.send_message(chat_id, "📋 Выберите категорию:", reply_markup=markup)

# Обработка выбора категории
@bot.message_handler(func=lambda message: message.text in ["☕ Кофе", "🍵 Чай", "🍴 Закуски"])
def handle_category_selection(message):
    if message.text == "☕ Кофе":
        show_coffee_menu(message.chat.id)
    elif message.text == "🍵 Чай":
        show_tea_menu(message.chat.id)
    elif message.text == "🍴 Закуски":
        show_snacks_menu(message.chat.id)

# Показ меню кофе
def show_coffee_menu(chat_id):
    coffee_menu = (
        "☕ Меню Кофе\n\n"
        "1. ☕ Эспрессо - 600 ₸\n"
        "2. ☕ Капучино - 1000 ₸\n"
        "3. ☕ Латте - 1200 ₸\n"
        "4. ☕ Американо - 800 ₸\n"
        "5. ☕ Мокко - 1100 ₸\n"
        "6. 🍹 Фраппе - 1300 ₸\n"
        "7. 🔙 Назад"
    )
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    for item in ["☕ Эспрессо", "☕ Капучино", "☕ Латте", "☕ Американо", "☕ Мокко", "🍹 Фраппе", "🔙 Назад"]:
        markup.add(telebot.types.KeyboardButton(item))
    bot.send_message(chat_id, coffee_menu, reply_markup=markup)

# Показ меню чая
def show_tea_menu(chat_id):
    tea_menu = (
        "🍵 Меню Чая\n"
        "1. 🍃 Зелёный чай - 600 ₸\n"
        "2. 🍂 Чёрный чай с бергамотом - 700 ₸\n"
        "3. 🌿 Иван-чай - 900 ₸\n"
        "4. 🍋 Чай с лимоном - 800 ₸\n"
        "5. 🔙 Назад"
    )
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    for item in ["🍃 Зелёный чай", "🍂 Чёрный чай с бергамотом", "🌿 Иван-чай", "🍋 Чай с лимоном", "🔙 Назад"]:
        markup.add(telebot.types.KeyboardButton(item))
    bot.send_message(chat_id, tea_menu, reply_markup=markup)

# Показ меню закусок
def show_snacks_menu(chat_id):
    snacks_menu = (
        "🍴 Меню Закусок\n"
        "1. 🥟 Бауырсаки - 700 ₸\n"
        "2. 🥧 Самса с мясом - 800 ₸\n"
        "3. 🍯 Чак-чак - 1000 ₸\n"
        "4. 🥟 Пирожки с картошкой - 900 ₸\n"
        "5. 🔙 Назад"
    )
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    for item in ["🥟 Бауырсаки", "🥧 Самса с мясом", "🍯 Чак-чак", "🥟 Пирожки с картошкой", "🔙 Назад"]:
        markup.add(telebot.types.KeyboardButton(item))
    bot.send_message(chat_id, snacks_menu, reply_markup=markup)

# Обработка выбора товара
@bot.message_handler(func=lambda message: message.text in ["☕ Эспрессо", "☕ Капучино", "☕ Латте", "☕ Американо", "☕ Мокко", "🍹 Фраппе","🍃 Зелёный чай", "🍂 Чёрный чай с бергамотом", "🌿 Иван-чай", "🍋 Чай с лимоном","🥟 Бауырсаки", "🥧 Самса с мясом", "🍯 Чак-чак", "🥟 Пирожки с картошкой", "🔙 Назад"])
def handle_order_selection(message):
    if message.text == "🔙 Назад":
        show_menu(message.chat.id)
    else:
        order_details = message.text
        bot.send_message(message.chat.id, "Введите количество:")
        bot.register_next_step_handler(message, add_to_cart, order_details)

def add_to_cart(message, order_details):
    if message.text == "🔙 Назад":
        show_menu(message.chat.id)
        return
    quantity = int(message.text.strip())
    student_id = get_student_id(message.chat.id)
    if student_id not in cart:
        cart[student_id] = []
    cart[student_id].append({"name": order_details, "quantity": quantity})
    bot.send_message(message.chat.id, f"✅ {order_details} x{quantity} добавлено в корзину. Выберите следующий товар или перейдите в корзину.")

def get_student_id(chat_id):
    cursor.execute("SELECT id FROM students WHERE chat_id = %s", (chat_id,))
    student = cursor.fetchone()
    return student[0] if student else None

def get_student_name(chat_id):
    cursor.execute("SELECT name FROM students WHERE chat_id = %s", (chat_id,))
    student = cursor.fetchone()
    return student[0] if student else None

# Обновление статуса заказа
@bot.message_handler(func=lambda message: message.text == "📦 Статус заказа")
def check_order_status(message):
    student_id = get_student_id(message.chat.id)
    cursor.execute("SELECT order_details, status FROM orders WHERE student_id = %s", (student_id,))
    orders = cursor.fetchall()
    if orders:
        status_message = "📦 Ваши заказы:\n"
        for order in orders:
            status_message += f"Заказ: {order[0]}, Статус: {order[1]}\n"
        bot.send_message(message.chat.id, status_message)
    else:
        bot.send_message(message.chat.id, "❌ У вас нет активных заказов.")

@bot.message_handler(func=lambda message: True)
def fallback_response(message):
    bot.send_message(message.chat.id, "❗ Извините, я не понимаю эту команду или сообщения. Пожалуйста, используйте кнопки или команды либо нажмите на /help ❗")

# Запуск бота
try:
    bot.polling(none_stop=True)
except Exception as e:
    print(f"Ошибка при запуске бота: {e}")


