
import logging

from groq import Groq

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException,
    Depends
)
from fastapi.responses import Response

from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware

from backend.auth import get_current_user
from backend.auth_routes import router as auth_router

from backend.config import (
    GROQ_API_KEY,
    MODEL,
    RAG_RETRIEVAL_LIMIT,
    validate_config
)

from backend.database import get_db_connection

from backend.services.upload_service import (
    process_uploaded_document
)

from backend.services.document_service import (
    get_user_documents,
    get_document
)

from backend.services.document_pipeline import (
    delete_document
)

from backend.services.conversation_service import (
    create_conversation,
    get_conversations,
    load_messages,
    save_message,
    update_conversation_title
)

from backend.services.memory_service import (
    process_memories,
    build_memory_context
)

from backend.services.ai_service import (
    generate_ai_response
)

from backend.services.evaluation_service import (
    evaluate_response
)

from backend.services.voice_service import (
    transcribe_audio
)

from backend.services.image_service import (
    process_image
)


logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 20 * 1024 * 1024
MAX_IMAGE_SIZE = 10 * 1024 * 1024


# ==========================================
# INITIALIZE APPLICATION
# ==========================================

validate_config()

groq_client = Groq(api_key=GROQ_API_KEY)


app = FastAPI(
    title="Klyrith AI API",
    description="Backend API for Klyrith AI",
    version="1.0.0"
)

app.include_router(auth_router)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str
    conversation_id: int | None = None


# ==========================================
# GENERAL ENDPOINTS
# ==========================================

@app.get("/")
def home():
    return {
        "message": "Klyrith AI API is running."
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


# ==========================================
# VOICE TRANSCRIPTION ENDPOINT
# ==========================================

@app.post("/voice/transcribe")
def voice_transcription(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):
    """
    Transcribe uploaded audio using local Faster-Whisper.

    Authentication is required.
    The transcription is returned as editable text.
    """

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No audio file selected."
        )

    try:
        audio_content = file.file.read(
            MAX_FILE_SIZE + 1
        )

        if not audio_content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded audio is empty."
            )

        if len(audio_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Audio file exceeds the 20 MB limit."
            )

        result = transcribe_audio(
            audio_content=audio_content,
            file_name=file.filename
        )

        return {
            "message": "Audio transcribed successfully.",
            "transcription": result["text"],
            "language": result["language"],
            "language_probability": result["language_probability"],
            "duration": result["duration"]
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Voice transcription endpoint failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Audio transcription failed."
        )

    finally:
        file.file.close()


# ==========================================
# OPENCV IMAGE PROCESSING ENDPOINT
# ==========================================

@app.post("/images/process")
def image_processing(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):
    """
    Validate and preprocess an uploaded image using OpenCV.

    Authentication is required.

    Accepts JPEG, PNG, and WebP.
    Returns an optimized JPEG image.
    """

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No image file selected."
        )

    try:
        image_content = file.file.read(
            MAX_IMAGE_SIZE + 1
        )

        if not image_content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded image is empty."
            )

        if len(image_content) > MAX_IMAGE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Image exceeds the 10 MB limit."
            )

        result = process_image(
            image_bytes=image_content
        )

        metadata = result["metadata"]

        return Response(
            content=result["image_bytes"],
            media_type="image/jpeg",
            headers={
                "X-Image-Format": metadata["format"],
                "X-Image-Width": str(metadata["width"]),
                "X-Image-Height": str(metadata["height"]),
                "X-Original-Width": str(metadata["original_width"]),
                "X-Original-Height": str(metadata["original_height"]),
                "X-Original-Size": str(metadata["original_size_bytes"]),
                "X-Processed-Size": str(metadata["processed_size_bytes"]),
                "Content-Disposition": "inline; filename=processed_image.jpg"
            }
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Image processing endpoint failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Image processing failed."
        )

    finally:
        file.file.close()


# ==========================================
# CONVERSATION ENDPOINTS
# ==========================================

@app.post("/conversations")
def new_conversation(
    current_user=Depends(get_current_user)
):

    user_id = current_user["user_id"]

    try:
        with get_db_connection() as connection:

            conversation_id = create_conversation(
                connection,
                user_id=user_id
            )

        return {
            "conversation_id": conversation_id,
            "title": "New conversation"
        }

    except Exception:
        logger.exception(
            "Conversation creation failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Could not create conversation."
        )


@app.get("/conversations")
def list_conversations(
    current_user=Depends(get_current_user)
):

    user_id = current_user["user_id"]

    try:
        with get_db_connection() as connection:

            conversations = get_conversations(
                connection,
                user_id=user_id
            )

        return {
            "total": len(conversations),

            "conversations": [
                {
                    "id": item[0],
                    "title": item[1],
                    "created_at": item[2]
                }
                for item in conversations
            ]
        }

    except Exception:
        logger.exception(
            "Conversation retrieval failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve conversations."
        )


@app.get("/conversations/{conversation_id}/messages")
def conversation_messages(
    conversation_id: int,
    current_user=Depends(get_current_user)
):

    user_id = current_user["user_id"]

    try:
        with get_db_connection() as connection:

            messages = load_messages(
                connection,
                conversation_id,
                user_id=user_id
            )

        if messages is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        return {
            "conversation_id": conversation_id,
            "messages": messages
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Message retrieval failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve messages."
        )


# ==========================================
# CHAT ENDPOINT
# ==========================================

@app.post("/chat")
def chat(
    request: ChatRequest,
    current_user=Depends(get_current_user)
):

    user_id = current_user["user_id"]

    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )

    if len(message) > 20000:
        raise HTTPException(
            status_code=400,
            detail="Message exceeds the 20,000 character limit."
        )

    try:
        with get_db_connection() as connection:

            # STEP 1: CREATE OR LOAD CONVERSATION

            conversation_id = request.conversation_id

            if conversation_id is None or conversation_id <= 0:

                conversation_id = create_conversation(
                    connection,
                    user_id=user_id
                )

            history = load_messages(
                connection,
                conversation_id,
                user_id=user_id
            )

            if history is None:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found."
                )

            # STEP 2: SAVE USER MESSAGE

            save_message(
                connection,
                conversation_id,
                "user",
                message,
                user_id=user_id
            )

            # STEP 3: UPDATE CONVERSATION TITLE

            if not history:

                update_conversation_title(
                    connection,
                    conversation_id,
                    message,
                    user_id=user_id
                )

            # STEP 4: PROCESS PERSISTENT MEMORY

            process_memories(
                connection,
                message,
                groq_client,
                MODEL,
                user_id=user_id
            )

            # STEP 5: BUILD MEMORY CONTEXT

            try:
                memory_context = build_memory_context(
                    connection,
                    user_id=user_id
                )

            except Exception:
                logger.exception(
                    "Memory retrieval failed."
                )

                memory_context = ""

            # STEP 6: CHECK PRIVATE DOCUMENT AVAILABILITY

            user_documents = get_user_documents(
                user_id
            )

            has_private_documents = any(
                document.get("status") == "completed"
                for document in user_documents
            )

            # STEP 7: GENERATE AI RESPONSE

            result = generate_ai_response(
                question=message,
                conversation_history=history,
                memory_context=memory_context,
                groq_client=groq_client,
                model=MODEL,
                retrieval_limit=RAG_RETRIEVAL_LIMIT,
                has_private_documents=has_private_documents,
                user_id=user_id
            )

            answer = result["answer"]

            # STEP 8: EVALUATE RESPONSE QUALITY

            try:
                evaluation = evaluate_response({
                    **result,
                    "route": result.get("route", "unknown")
                })

            except Exception:
                logger.exception(
                    "Response evaluation failed."
                )

                evaluation = {
                    "status": "unavailable",
                    "checks": {},
                    "warnings": [
                        "Response evaluation could not be completed."
                    ]
                }

            # STEP 9: SAVE ASSISTANT RESPONSE

            save_message(
                connection,
                conversation_id,
                "assistant",
                answer,
                user_id=user_id
            )

            # STEP 10: RETURN RESPONSE

            return {
                "conversation_id": conversation_id,
                "user_message": message,
                "answer": answer,
                "sources": result.get("sources", []),
                "citations": result.get("citations", []),
                "retrieved_chunks": result.get("retrieved_chunks", 0),
                "reranked_chunks": result.get("reranked_chunks", 0),
                "generation_mode": result.get("generation_mode", "unknown"),
                "tools_used": result.get("tools_used", []),
                "evaluation": evaluation
            }

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Chat request failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Klyrith AI could not process your message."
        )


# ==========================================
# DOCUMENT ENDPOINTS
# ==========================================

@app.post("/documents/upload")
def upload_document(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):

    user_id = current_user["user_id"]

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file selected."
        )

    try:
        file_content = file.file.read(
            MAX_FILE_SIZE + 1
        )

        if not file_content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty."
            )

        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 20 MB limit."
            )

        return process_uploaded_document(
            file_name=file.filename,
            file_content=file_content,
            user_id=user_id
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Document processing failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Document processing failed."
        )

    finally:
        file.file.close()


@app.get("/documents")
def list_documents(
    current_user=Depends(get_current_user)
):

    user_id = current_user["user_id"]

    try:
        documents = get_user_documents(
            user_id
        )

        return {
            "total_documents": len(documents),
            "documents": documents
        }

    except Exception:
        logger.exception(
            "Document retrieval failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve documents."
        )


@app.get("/documents/{document_id}")
def document_details(
    document_id: str,
    current_user=Depends(get_current_user)
):

    user_id = current_user["user_id"]

    try:
        document = get_document(
            document_id,
            user_id
        )

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        return document

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Document details retrieval failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve document."
        )


@app.delete("/documents/{document_id}")
def remove_document(
    document_id: str,
    current_user=Depends(get_current_user)
):

    user_id = current_user["user_id"]

    try:
        document = delete_document(
            document_id=document_id,
            user_id=user_id
        )

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        return {
            "message": "Document deleted successfully.",
            "document_id": document_id,
            "file_name": document["file_name"],
            "status": "deleted"
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Document deletion failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Document deletion failed."
        )
