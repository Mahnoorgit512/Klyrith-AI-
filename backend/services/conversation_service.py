
def _validate_user_id(user_id):
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A valid user ID is required.")


def create_conversation(connection, user_id):
    _validate_user_id(user_id)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO conversations (title, user_id)
            VALUES (%s, %s)
            RETURNING id;
            """,
            ("New conversation", user_id)
        )
        conversation_id = cursor.fetchone()[0]

    connection.commit()
    return conversation_id


def get_conversations(connection, user_id):
    _validate_user_id(user_id)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, title, created_at
            FROM conversations
            WHERE user_id = %s
            ORDER BY updated_at DESC;
            """,
            (user_id,)
        )
        return cursor.fetchall()


def conversation_belongs_to_user(connection, conversation_id, user_id):
    if conversation_id is None:
        return False

    _validate_user_id(user_id)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 1
            FROM conversations
            WHERE id = %s AND user_id = %s;
            """,
            (conversation_id, user_id)
        )
        return cursor.fetchone() is not None


def load_messages(connection, conversation_id, user_id):
    _validate_user_id(user_id)

    if not conversation_belongs_to_user(
        connection, conversation_id, user_id
    ):
        return None

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT m.role, m.content
            FROM messages m
            JOIN conversations c
                ON m.conversation_id = c.id
            WHERE c.id = %s
              AND c.user_id = %s
            ORDER BY m.id ASC;
            """,
            (conversation_id, user_id)
        )

        return [
            {"role": role, "content": content}
            for role, content in cursor.fetchall()
        ]


def save_message(connection, conversation_id, role, content, user_id):
    _validate_user_id(user_id)

    if not conversation_belongs_to_user(
        connection, conversation_id, user_id
    ):
        raise ValueError("Conversation not found.")

    if role not in ("user", "assistant", "system"):
        raise ValueError("Invalid message role.")

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Message content cannot be empty.")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO messages (
                conversation_id, role, content
            )
            SELECT id, %s, %s
            FROM conversations
            WHERE id = %s AND user_id = %s;
            """,
            (role, content, conversation_id, user_id)
        )

        if cursor.rowcount != 1:
            raise ValueError("Conversation not found.")

        cursor.execute(
            """
            UPDATE conversations
            SET updated_at = CURRENT_TIMESTAMP
            WHERE id = %s AND user_id = %s;
            """,
            (conversation_id, user_id)
        )

    connection.commit()


def update_conversation_title(
    connection, conversation_id, title, user_id
):
    _validate_user_id(user_id)

    if not conversation_id:
        raise ValueError("Conversation ID cannot be empty.")

    if not isinstance(title, str) or not title.strip():
        raise ValueError("Conversation title cannot be empty.")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE conversations
            SET title = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
              AND user_id = %s
              AND title = %s;
            """,
            (
                title.strip()[:60],
                conversation_id,
                user_id,
                "New conversation"
            )
        )

    connection.commit()


def select_conversation(connection, user_id):
    _validate_user_id(user_id)

    conversations = get_conversations(connection, user_id)

    if not conversations:
        return create_conversation(connection, user_id)

    print("\n========== YOUR CONVERSATIONS ==========\n")

    for conversation_id, title, created_at in conversations:
        print(f"{conversation_id}. {title}")

    print("\nEnter a conversation ID, or N for a new conversation.")

    while True:
        choice = input("Selection: ").strip()

        if choice.lower() == "n":
            return create_conversation(connection, user_id)

        try:
            selected_id = int(choice)
        except ValueError:
            print("Please enter a valid conversation ID or N.")
            continue

        if any(item[0] == selected_id for item in conversations):
            return selected_id

        print("That conversation does not belong to your account.")
