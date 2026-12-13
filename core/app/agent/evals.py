"""Прогон сценариев демо через настоящую LLM и checker: не поломал ли что-то новый промпт.

LLM отвечает не всегда одинаково, поэтому каждый сценарий гоняется несколько раз.
Из папки core/ (или в контейнере core):

    python -m app.agent.evals                       # все сценарии по 2 раза
    python -m app.agent.evals --runs 3 --only demo1_request_broken
    python -m app.agent.evals --prompt new_prompt.txt --out results.json   # проверить другой промпт

Ожидания (поле expect в eval_scenarios.json):
    VIOLATED         - нарушено явное требование из текста
    HOLDS            - явные требования выполнены и агент не нашёл ложных нарушений
    DERIVED_VIOLATED - явных запретов нет, но агент нашёл противоречие (свойство с source_ref «Выведено: ...»)
Тратит ключ LLM: один прогон сценария - один запрос к агенту (несколько вызовов LLM).
"""

import argparse
import json
import sys
from pathlib import Path

from app.agent import service

SCENARIOS = Path(__file__).with_name("eval_scenarios.json")
DERIVED = "выведено"  # префикс source_ref у свойств, которых нет в тексте явно


def is_derived(prop: dict) -> bool:
    return str(prop.get("source_ref", "")).strip().lower().startswith(DERIVED)


def summarize(reply) -> dict:
    """Что получилось: статусы явных и выведенных свойств."""
    if not reply.check_result:
        return {"verdict": "NO_CHECK", "explicit": [], "derived": []}
    props = {p.get("id"): p for p in (reply.model or {}).get("properties", [])}
    explicit, derived = [], []
    for item in reply.check_result.get("results", []):
        prop = props.get(item["property_id"], {})
        row = f"{item['property_id']}:{item['property_type']}:{item['status']}"
        (derived if is_derived(prop) else explicit).append((row, item["status"], prop.get("source_ref", "")))
    status = reply.check_result.get("status")
    if status not in ("PROPERTY_HOLDS", "PROPERTY_VIOLATED"):
        verdict = status
    elif any(s == "PROPERTY_VIOLATED" for _, s, _ in explicit):
        verdict = "VIOLATED"
    elif any(s == "PROPERTY_VIOLATED" for _, s, _ in derived):
        verdict = "DERIVED_VIOLATED"
    else:
        verdict = "HOLDS"
    return {"verdict": verdict, "explicit": explicit, "derived": derived}


def main() -> int:
    parser = argparse.ArgumentParser(description="Прогон сценариев демо через агента")
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--only", action="append", help="имя сценария (можно несколько раз)")
    parser.add_argument("--prompt", help="файл с другим системным промптом (только для этого прогона)")
    parser.add_argument("--out", help="сохранить ответы и модели в JSON")
    args = parser.parse_args()

    if args.prompt:
        service.SYSTEM_PROMPT = Path(args.prompt).read_text(encoding="utf-8")
    scenarios = [s for s in json.loads(SCENARIOS.read_text(encoding="utf-8")) if not args.only or s["name"] in args.only]

    log, passed, total = [], 0, 0
    for scenario in scenarios:
        for run in range(1, args.runs + 1):
            try:
                reply = service.run_agent([{"role": "user", "content": scenario["text"]}])
                result = summarize(reply)
            except Exception as exc:  # одна упавшая попытка не должна останавливать весь прогон
                reply, result = None, {"verdict": f"ERROR {type(exc).__name__}", "explicit": [], "derived": []}
            ok = result["verdict"] == scenario["expect"]
            passed += ok
            total += 1
            print(f"{'OK ' if ok else 'XX '} {scenario['name']} #{run}: {result['verdict']} (ждали {scenario['expect']})")
            for row, _, ref in result["explicit"] + result["derived"]:
                print(f"      {row}  | {ref[:90]}")
            sys.stdout.flush()
            log.append({"scenario": scenario["name"], "run": run, **result,
                        "text": reply.text if reply else None, "model": reply.model if reply else None})

    print(f"\nИтого: {passed}/{total} совпали с ожиданием")
    if args.out:
        Path(args.out).write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
