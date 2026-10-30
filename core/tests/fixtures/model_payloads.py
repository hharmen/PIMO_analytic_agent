import json


def nested_model_arguments(model):
    return json.dumps({"model": json.dumps(model, ensure_ascii=False)}, ensure_ascii=False)


def truncated_model_arguments(model, size):
    return json.dumps({"model": json.dumps(model, ensure_ascii=False)[:size]}, ensure_ascii=False)
