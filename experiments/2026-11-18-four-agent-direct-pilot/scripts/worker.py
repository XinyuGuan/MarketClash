import sys
from pathlib import Path

sys.path.insert(0, "/root/marketclash/tools")
import evaluate
from progress import worker

evaluate.CHUNK_DAYS = 4
evaluate.BOT_FIELDS += ("conversions", "decisions")
worker(Path(sys.argv[1]), n_jobs=4, runtime=Path("/workspace"))
