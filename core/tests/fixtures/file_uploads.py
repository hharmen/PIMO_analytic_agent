def requirement_upload(text, filename="requirements.txt"):
    return {"file": (filename, text.encode("utf-8"), "text/plain")}
