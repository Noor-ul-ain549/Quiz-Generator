import json
import os
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

st.set_page_config(page_title="AI Quiz Generator", page_icon="🧠", layout="centered")
st.title("AI Quiz Generator")
st.caption("Generate interactive multiple-choice quizzes powered by Groq")

# API key from environment or sidebar input
env_key = os.getenv("GROQ_API_KEY", "")
api_key = st.sidebar.text_input(
    "Groq API Key",
    value=env_key,
    type="password",
    help="Get a free API key from console.groq.com",
)

model_name = st.sidebar.selectbox(
    "Model",
    options=[
        "llama-3.1-8b-instant",
        "openai/gpt-oss-20b",
    ],
    index=0,
    help="Check Groq Console model docs for current free-tier availability and daily rate limits.",
)

difficulty = st.sidebar.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)
num_questions = st.sidebar.slider("Number of Questions", min_value=3, max_value=10, value=5)

source_text = st.text_area(
    "Enter a topic or paste study notes",
    height=140,
    placeholder="Example: Operating systems deadlock conditions, or paste lecture notes here...",
)

if "quiz_data" not in st.session_state:
    st.session_state.quiz_data = None
if "submitted" not in st.session_state:
    st.session_state.submitted = False


def generate_quiz(client: Groq, model: str, content: str, level: str, count: int) -> list[dict]:
    """Request a JSON-formatted multiple-choice quiz from Groq."""
    system_prompt = (
        "You are a quiz generator. Return ONLY valid JSON matching this schema:\n"
        '{"questions": [{"question": "...", "options": ["A) ...", "B) ...", "C) ...", "D) ..."], '
        '"answer_index": 0, "explanation": "..."}]}\n'
        "Rules:\n"
        "- Provide exactly 4 options per question.\n"
        "- answer_index must be an integer from 0 to 3.\n"
        "- Keep explanations brief and factual."
    )
    user_prompt = (
        f"Create {count} {level} multiple-choice questions based on:\n{content.strip()}"
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.4,
        response_format={"type": "json_object"},
    )

    raw_content = response.choices[0].message.content or "{}"
    parsed = json.loads(raw_content)
    questions = parsed.get("questions", [])
    if not isinstance(questions, list) or not questions:
        raise ValueError("Model returned an empty or invalid quiz structure.")
    return questions


if st.button("Generate Quiz", type="primary"):
    if not api_key.strip():
        st.error("Please enter your GROQ_API_KEY in the sidebar or a .env file.")
    elif not source_text.strip():
        st.warning("Please enter a topic or paste study notes first.")
    else:
        try:
            with st.spinner("Generating quiz..."):
                groq_client = Groq(api_key=api_key.strip())
                st.session_state.quiz_data = generate_quiz(
                    client=groq_client,
                    model=model_name,
                    content=source_text,
                    level=difficulty,
                    count=num_questions,
                )
                st.session_state.submitted = False
        except Exception as exc:
            st.error(f"Failed to generate quiz: {exc}")

quiz = st.session_state.quiz_data
if quiz:
    st.divider()
    with st.form("quiz_form"):
        user_choices = []
        for idx, item in enumerate(quiz):
            q_text = item.get("question", f"Question {idx + 1}")
            options = item.get("options", [])
            choice = st.radio(
                f"**Q{idx + 1}. {q_text}**",
                options=options,
                index=None,
                key=f"q_{idx}",
            )
            user_choices.append(choice)

        submitted = st.form_submit_button("Submit Answers")
        if submitted:
            st.session_state.submitted = True

    if st.session_state.submitted:
        score = 0
        st.divider()
        st.subheader("Results")
        for idx, item in enumerate(quiz):
            options = item.get("options", [])
            correct_idx = item.get("answer_index", 0)
            correct_opt = options[correct_idx] if 0 <= correct_idx < len(options) else ""
            chosen_opt = user_choices[idx]

            is_correct = chosen_opt == correct_opt
            if is_correct:
                score += 1
                st.success(f"Q{idx + 1}: Correct ({correct_opt})")
            else:
                st.error(
                    f"Q{idx + 1}: Your answer: {chosen_opt or 'None'} | Correct: {correct_opt}"
                )
            if item.get("explanation"):
                st.caption(f"Explanation: {item['explanation']}")

        st.info(f"Final Score: {score} / {len(quiz)}")