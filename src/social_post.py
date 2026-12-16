"""A workflow az oldal kirakása után futtatja: kiteszi a sorban álló Facebook- és Instagram-posztokat."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import social  # noqa: E402

if __name__ == "__main__":
    try:
        social.post()
    except Exception as exc:  # a posztolás hibája soha ne buktassa a workflow-t
        print("Közösségi posztolás kihagyva:", exc)
