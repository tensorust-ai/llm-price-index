"""Writes data/tiers.csv: the capability tier of every first-party model, by the lab's own product line.
Rules (one line per pattern, first match wins) are the method; edit them and rerun build.py to test another view."""
import csv, glob, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
FIRST_PARTY = {"anthropic", "openai", "google", "mistral", "xai", "deepseek", "cohere"}
RULES = [
    # (provider, regex on model id, tier, reason)
    ("*", r"embed|embedding|ada-002", "excluded", "embedding model (no output price)"),
    ("*", r"cyber|healthcare|-law|rosalind|codex|search-api|codestral|grok-build|^chat-latest$", "excluded", "domain or task specialist variant, or a moving alias"),
    ("mistral", r"^(zai-|deepseek-)", "excluded", "third-party model resold by the provider"),
    ("anthropic", r"fable|opus", "flagship", "Anthropic Fable and Opus lines"),
    ("anthropic", r"sonnet", "mid", "Anthropic Sonnet line"),
    ("anthropic", r"haiku", "small", "Anthropic Haiku line"),
    ("openai", r"astra|-pro$|^o1(-pro)?$|^o3-pro$|^gpt-4-0613$|^gpt-4-turbo|^gpt-5\.5$|^gpt-5\.6-sol$", "flagship", "OpenAI top line of its generation (Astra, Pro, o1/o3-pro, GPT-4, GPT-5.5, GPT-5.6 Sol)"),
    ("openai", r"luna|mini|nano|gpt-3\.5", "small", "OpenAI small line (Luna, mini, nano, GPT-3.5)"),
    ("openai", r"sol|terra|^gpt-5(\.\d)?$|^gpt-4\.1$|^gpt-4o|^o3$", "mid", "OpenAI general line below the top (Sol, Terra, GPT-5.x base, GPT-4.1, GPT-4o, o3)"),
    ("google", r"carbon|argon|-pro", "flagship", "Gemini Pro and Gemini 4 Carbon/Argon"),
    ("google", r"hydrogen", "mid", "Gemini 4 Hydrogen"),
    ("google", r"flash", "small", "Gemini Flash and Flash-Lite"),
    ("xai", r"^grok-4", "flagship", "Grok 4 line (xAI's only general line)"),
    ("mistral", r"large", "flagship", "Mistral Large"),
    ("mistral", r"small|ministral", "small", "Mistral Small and Ministral"),
    ("deepseek", r"pro", "flagship", "DeepSeek V4 Pro"),
    ("deepseek", r"flash", "small", "DeepSeek Flash"),
    ("cohere", r"command-r-plus", "flagship", "Cohere Command R+"),
]
def tier(provider, model):
    for p, rx, t, why in RULES:
        if p in ("*", provider) and re.search(rx, model):
            return t, why
    return "unclassified", "no rule"
def main():
    seen = set()
    for f in glob.glob(str(ROOT / "raw" / "**" / "*.json"), recursive=True):
        for m in json.load(open(f, encoding="utf-8"))["models"]:
            if m["provider"] in FIRST_PARTY:
                seen.add((m["provider"], m["model"]))
    (ROOT / "data").mkdir(exist_ok=True)
    with open(ROOT / "data" / "tiers.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["provider", "model", "tier", "rule"])
        for p, m in sorted(seen):
            w.writerow([p, m, *tier(p, m)])
    return seen
if __name__ == "__main__":
    main()
