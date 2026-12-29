
from backend.services.document_extractor import extract_text
from backend.services.document_pipeline import ingest_document


def process_uploaded_document(
    file_name,
    file_content,
    user_id
):
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A valid user ID is required.")

    if not file_name or not isinstance(file_name, str):
        raise ValueError("File name cannot be empty.")

    if not file_content:
        raise ValueError("File content cannot be empty.")

    extracted_text = extract_text(
        file_name=file_name,
        file_content=file_content
    )

    if not extracted_text or not extracted_text.strip():
        raise ValueError("No readable text was extracted from the document.")

    file_type = file_name.rsplit(".", 1)[-1].lower()

    result = ingest_document(
        document_text=extracted_text,
        file_name=file_name,
        file_type=file_type,
        user_id=user_id
    )

    return {
        "message": "Document uploaded and indexed successfully.",
        "file_name": file_name,
        "extracted_characters": len(extracted_text),
        **result
    }
