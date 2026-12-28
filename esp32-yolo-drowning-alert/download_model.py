from pathlib import Path
from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parent
hf_hub_download(
    repo_id='tonett/drowningv1',
    filename='best.pt',
    local_dir=str(ROOT),
)
print('Model downloaded to:', ROOT / 'best.pt')
