import json, os
import requests
import streamlit as st

st.set_page_config(page_title="LOOPMIND", page_icon="♻️", layout="wide")

SYSTEM = """You are LOOPMIND, a circular design partner for school and community projects.
Use mainly the listed materials and respect the budget, tools and builder.
Never suggest burning or melting plastic, or reusing containers that held chemicals.
Say what is uncertain. Do not invent environmental impact figures."""

PROVIDERS = {  # name: (default model, key variable)
    "Gemini": ("gemini-3.5-flash-lite", "AQ.Ab8RN6Iz9Yfni7tM0X04JThtlN86fbpbfs4IAJXJ00g-BGVduA")
}
FIELDS = ["name", "summary", "cost", "difficulty", "durability", "limits"]

DEMO_IDEAS = {"ideas": [
    dict(zip(FIELDS, ["Newspaper seedling pots", "Folded pots for short-term seedlings.",
                      "Very low", "Easy", "Days to a few weeks", "Softens when wet."])),
    dict(zip(FIELDS, ["Cardboard tube sleeves", "Cut tubes that hold soil for one seedling.",
                      "Very low", "Easy", "A few weeks", "Can grow mould if waterlogged."])),
    dict(zip(FIELDS, ["Bottle planters", "Cut bottles with drainage holes.",
                      "Low", "Medium", "Reusable", "Adult should cut; cover sharp edges."])),
]}
DEMO_PLAN = """**Materials:** newspaper, soil, seeds, a tray. **Tools:** a small jar.

1. Fold a newspaper sheet into a long strip.
2. Roll it around the jar, leaving extra paper below the base.
3. Fold the extra paper under and press firmly.
4. Remove the jar, fill with soil and stand the pots close together in the tray.
5. Water gently.

**Limits:** temporary use only. Test one pot with water for two days first."""


def ask(prompt, as_json=False):
    """Send one prompt to the chosen provider and return its text."""
    if provider == "Gemini":
        cfg = {"responseMimeType": "application/json"} if as_json else {}
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key},
            json={"systemInstruction": {"parts": [{"text": SYSTEM}]},
                  "contents": [{"parts": [{"text": prompt}]}],
                  "generationConfig": cfg},
            timeout=60)
        r.raise_for_status()
        parts = r.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)

    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    body = {"model": model, "messages": messages}
    if provider == "Groq":
        if as_json:
            body["response_format"] = {"type": "json_object"}
        r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                          headers={"Authorization": f"Bearer {key}"}, json=body, timeout=60)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]

    body["stream"] = False
    if as_json:
        body["format"] = "json"
    r = requests.post("http://localhost:11434/api/chat", json=body, timeout=280)
    r.raise_for_status()
    return r.json()["message"]["content"]


def run(prompt, as_json=False):
    """Call the AI and show a readable error instead of crashing."""
    try:
        with st.spinner("Designing..."):
            text = ask(prompt, as_json)
        if not as_json:
            return text
        ideas = json.loads(text)["ideas"][:3]
        return [{f: str(i[f]) for f in FIELDS} for i in ideas]
    except requests.HTTPError as e:
        code = e.response.status_code
        st.error(f"{provider} returned error {code}. Check the key and model name. "
                 "429 means the free limit is reached; wait or switch provider.")
    except requests.RequestException:
        st.error(f"Could not reach {provider}. Check the connection or switch provider.")
    except (KeyError, IndexError, TypeError, ValueError):
        st.error("The AI reply was not in the expected format. Press the button again.")


with st.sidebar:
    st.header("AI engine")
    provider = st.selectbox("Provider", list(PROVIDERS))
    default_model, env = PROVIDERS[provider]
    model = st.text_input("Model", default_model, key=f"model_{provider}") if default_model else ""
    key = ""
    if env:
        key = st.text_input("API key", type="password", key=f"key_{provider}") or os.getenv(env, "")

demo = provider == "Saved example"
s = st.session_state

st.title("LOOPMIND")
st.write("Turn what you throw away into something you need.")
if demo:
    st.warning("Saved example: fixed seedling-pot content, not live AI. Your inputs are ignored.")

left, right = st.columns(2)
have = left.text_area("What do you have? Include quantity and condition",
                      "20 old newspapers, 10 cardboard tubes, 6 clean plastic bottles")
need = right.text_area("What do you need?", "Low-cost seedling containers for our school garden")
budget = left.text_input("Budget", "Under ₹100")
tools = right.text_input("Tools available", "Scissors, tape, ruler")
builder = st.selectbox("Who will build it?", ["Students with a teacher", "Adults", "Young children with adults"])
brief = f"Materials: {have}\nNeed: {need}\nBudget: {budget}\nTools: {tools}\nBuilder: {builder}"

if st.button("Discover designs", type="primary"):
    if not (have.strip() and need.strip()):
        st.error("Fill in both what you have and what you need.")
    elif env and not key:
        st.error("Enter an API key in the sidebar.")
    else:
        ideas = DEMO_IDEAS["ideas"] if demo else run(
            brief + '\nGive exactly 3 different designs as JSON: {"ideas":[{'
            + ",".join(f'"{f}":"short text"' for f in FIELDS) + "}]}", True)
        if ideas:
            s.ideas, s.brief, s.demo = ideas, brief, demo
            s.pop("versions", None)

if "ideas" in s:
    st.subheader("Compare designs")
    for n, (col, idea) in enumerate(zip(st.columns(len(s.ideas)), s.ideas)):
        with col.container(border=True):
            st.markdown(f"#### {idea['name']}")
            st.write(idea["summary"])
            for f in FIELDS[2:]:
                st.markdown(f"**{f.title()}:** {idea[f]}")
            if st.button("Build this one", key=f"pick{n}"):
                if s.demo and n:
                    st.info("The saved example only has a blueprint for the first design.")
                elif not s.demo and env and not key:
                    st.error("Enter an API key in the sidebar.")
                else:
                    plan = DEMO_PLAN if s.demo else run(
                        f"{s.brief}\nWrite a short blueprint for this design: {json.dumps(idea)}\n"
                        "Include materials, tools, numbered steps, safety, limits and one simple test.")
                    if plan:
                        s.chosen, s.versions = idea["name"], [("First design", plan)]

if "versions" in s:
    st.subheader(f"Blueprint: {s.chosen}, version {len(s.versions)}")
    note, plan = s.versions[-1]
    st.caption(note)
    st.markdown(plan)

    if not s.demo:
        feedback = st.text_input("What happened when you tested it?",
                                 placeholder="The pot collapsed when wet")
        if st.button("Improve design") and feedback.strip():
            new = run(f"{s.brief}\nCurrent blueprint:\n{plan}\nTest result: {feedback}\n"
                      "Say what you changed and why, then give the revised blueprint.")
            if new:
                s.versions.append((f"Revised after test: {feedback}", new))
                st.rerun()

    history = "\n\n".join(f"## Version {i}: {n}\n\n{p}" for i, (n, p) in enumerate(s.versions, 1))
    st.download_button("Download design history", f"# {s.chosen}\n\n{s.brief}\n\n{history}",
                       "loopmind_design.md")
    st.caption("AI suggestions need human checking. Test before use.")
