
from groq import Groq

from backend.config import (
    GROQ_API_KEY,
    MODEL,
    RAG_RETRIEVAL_LIMIT,
    validate_config
)

from backend.database import get_db_connection

from backend.services.conversation_service import (
    create_conversation,
    load_messages,
    save_message,
    update_conversation_title,
    select_conversation
)

from backend.services.memory_service import (
    process_memories,
    display_memories,
    build_memory_context
)

from rag.generation import generate_rag_answer


client = None


# ==========================================
# 1. RESPONSE PRESENTATION
# ==========================================

def display_sources(sources):
    if not sources:
        return

    print("\nSources")

    for source in sources:
        reference = source.get("reference", "Unknown")
        source_name = source.get("source", "Unknown")

        print(f"  [{reference}] {source_name}")

    print()


# ==========================================
# 2. AI GENERATION
# ==========================================

def generate_standard_response(question, history, memory_context):
    system_prompt = f"""
You are Klyrith AI, a helpful AI assistant.

The knowledge retrieval system is temporarily unavailable.

Answer naturally using your general knowledge.
Do not claim that you retrieved information from documents
or searched external websites.

Relevant persistent user memory:

{memory_context if memory_context else "No saved memories available."}

Be clear and honest about uncertainty.
"""

    messages = [
        {
            "role": "system",
            "content": system_prompt
        }
    ]

    messages.extend(history[-12:])

    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.2
    )

    return response.choices[0].message.content


def generate_ai_response(question, history, memory_context):

    try:
        result = generate_rag_answer(
            question=question,
            groq_client=client,
            model=MODEL,
            limit=RAG_RETRIEVAL_LIMIT,
            conversation_history=history[:-1],
            memory_context=memory_context
        )

        answer = result.get("answer", "")
        sources = result.get("sources", [])

        if not answer:
            raise ValueError(
                "RAG generation returned an empty answer."
            )

        return answer, sources

    except Exception as error:
        print(f"\n[RAG generation failed: {error}]")
        print(
            "[Using standard LLM fallback. "
            "This answer is not RAG-grounded.]"
        )

        fallback_answer = generate_standard_response(
            question=question,
            history=history,
            memory_context=memory_context
        )

        if not fallback_answer:
            raise RuntimeError(
                "The fallback LLM returned an empty response."
            )

        return fallback_answer, []


# ==========================================
# 3. CHAT APPLICATION
# ==========================================

def chat(connection, conversation_id):
    history = load_messages(connection, conversation_id)

    print(f"\nKlyrith AI | Conversation {conversation_id}")
    print("Type /new to start a new conversation.")
    print("Type /memories to view saved memories.")
    print("Type /exit to close Klyrith AI.\n")

    while True:
        user_input = input("You: ").strip()

        if not user_input:
            continue

        if user_input.lower() == "/exit":
            print("\nYour conversation has been saved.")
            break

        if user_input.lower() == "/new":
            return "new"

        if user_input.lower() == "/memories":
            display_memories(connection)
            continue

        save_message(
            connection,
            conversation_id,
            "user",
            user_input
        )

        if not history:
            update_conversation_title(
                connection,
                conversation_id,
                user_input
            )

        history.append({
            "role": "user",
            "content": user_input
        })

        process_memories(
            connection,
            user_input,
            client,
            MODEL
        )

        try:
            memory_context = build_memory_context(connection)

        except Exception as error:
            print(f"[Memory retrieval skipped: {error}]")
            memory_context = ""

        try:
            ai_response, sources = generate_ai_response(
                question=user_input,
                history=history,
                memory_context=memory_context
            )

            save_message(
                connection,
                conversation_id,
                "assistant",
                ai_response
            )

            history.append({
                "role": "assistant",
                "content": ai_response
            })

            print(f"\nKlyrith AI:\n\n{ai_response}\n")

            display_sources(sources)

        except Exception as error:
            print(f"\nAI response failed: {error}\n")


# ==========================================
# 4. MAIN APPLICATION
# ==========================================

def main():
    global client

    try:
        validate_config()

        client = Groq(api_key=GROQ_API_KEY)

        with get_db_connection() as connection:

            print("Successfully connected to PostgreSQL!")

            conversation_id = select_conversation(connection)

            while True:

                result = chat(connection, conversation_id)

                if result == "new":
                    conversation_id = create_conversation(connection)

                    print(
                        f"\nNew conversation created. "
                        f"ID: {conversation_id}\n"
                    )

                else:
                    break

    except Exception as error:
        print(f"\nKlyrith AI startup failed: {error}")


if __name__ == "__main__":
    main()
