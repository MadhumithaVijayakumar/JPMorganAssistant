import streamlit as st
import pdfplumber
import os
import requests
import re
import json

# Set Streamlit page config
st.set_page_config(page_title="JPM AI Assistant", layout="wide")

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "doc_chunks" not in st.session_state:
    st.session_state.doc_chunks = []

# Top row: Logo and title
col1, col2 = st.columns([1, 5])
with col1:
    st.image("jp-morgan-main-horizontal-logo-1 (1).png", width=100)
with col2:
    st.markdown(
        "<p style='color:#331c0f; font-size:42px; font-weight:bold; display:inline;'>👩‍💻 Hi! I am Beta </p>"
        "<p style='font-size:32px; display:inline; color: gray;'> - J.P. Morgan's AI Assistant</p>",
        unsafe_allow_html=True)

st.markdown("Ask about products or upload a document for help!")

# --- Clear Conversation Button ---
if st.button("Clear Conversation"):
    st.session_state.messages = []  # Reset the messages
    st.session_state.doc_chunks = []  # Reset the document chunks
    st.success("Conversation cleared!")


# --- Helper Function: Chunking ---
def split_text_into_chunks(text, chunk_size=800):
    return [text[i:i + chunk_size] for i in range(0, len(text), chunk_size)]


# --- Helper Function: Find Best Chunk ---
def find_relevant_chunk(question, chunks):
    print("Inside find_relevant_chunk function")
    question_words = question.lower().split()
    best_score = 0
    best_chunk = ""
    for chunk in chunks:
        score = sum(word in chunk.lower() for word in question_words)
        if score > best_score:
            best_score = score
            best_chunk = chunk
            print("Best chunk:", best_chunk)
    return best_chunk


# --- Load Knowledge Base (backend) ---
knowledge_text = ""
knowledge_chunks = []
try:
    with pdfplumber.open(
            "KnowledgeBase.pdf"
    ) as pdf:  # Make sure knowledge_base.pdf is in project files
        knowledge_text = "\n".join(
            [page.extract_text() for page in pdf.pages if page.extract_text()])
    knowledge_chunks = split_text_into_chunks(knowledge_text)
    st.session_state.knowledge_loaded = True
except Exception as e:
    st.session_state.knowledge_loaded = False
    st.error(f"❌ Failed to load backend knowledge base: {e}")

# --- User File Upload ---
uploaded_file = st.file_uploader(
    "📎 Upload a document (PDF)",
    type=["pdf"],
    help="Upload your own file for specific questions.")
if uploaded_file:
    with pdfplumber.open(uploaded_file) as pdf:
        doc_text = "\n".join(
            [page.extract_text() for page in pdf.pages if page.extract_text()])
    st.session_state.doc_chunks = split_text_into_chunks(doc_text)
    #print("Document chunks:", st.session_state.doc_chunks)

    st.success("📄 Document uploaded and processed!")


# --- Alpha Vantage API Integration ---
def fetch_stock_data(symbol, api_key):
    print("Inside fetch_stock_data function")
    url = f'https://www.alphavantage.co/query?function=TIME_SERIES_MONTHLY&symbol={symbol}&apikey={api_key}'
    response = requests.get(url)
    data = response.json()
    print("Data:", data)
    if "Monthly Time Series" in data:
        time_series = data["Monthly Time Series"]
        latest_time = list(time_series.keys())[0]
        latest_data = time_series[latest_time]
        latest_open = float(latest_data["1. open"])
        latest_high = float(latest_data["2. high"])
        latest_low = float(latest_data["3. low"])
        latest_close = float(latest_data["4. close"])
        latest_volume = int(latest_data["5. volume"])
        # Try to load investment history from the JSON file
        try:
            with open("InvestmentHistory.json", "r") as file:
                investment_data = json.load(file)

            # Look for the symbol in the investment history
            shares_owned = 0
            for investment in investment_data.get("investments", []):
                if investment["symbol"].upper() == symbol.upper():
                    shares_owned = investment["shares"]
                    print(f"Shares owned of {symbol}: {shares_owned}")
                    break

        except FileNotFoundError:
            shares_owned = 0
            print("No investment history file found.")
        except json.JSONDecodeError:
            shares_owned = 0
            print("Error decoding investment history file.")

        # Create a response sentence
        response_text = (
            f"Monthly stock performance for {symbol} as of {latest_time}: Open:{latest_open:.2f},High: ${latest_high:.2f}, Low:{latest_low:.2f}, Close:{latest_close:.2f}, Volume: {latest_volume} shares.You own {shares_owned} shares of {symbol} as of today."
        )
        print(response_text)
        return response_text
    else:
        return f"Sorry, I couldn't fetch data for the stock symbol {symbol}. Please check the symbol and try again."


# --- Helper Function: Format Response ---
def format_response(response_text):
    # Regular expression to insert spaces between words that got joined together
    formatted_text = re.sub(
        r'([a-zA-Z])([A-Z])', r'\1 \2',
        response_text)  # Add space between concatenated words
    formatted_text = re.sub(
        r'(\d)([A-Za-z])', r'\1 \2',
        formatted_text)  # Add space between numbers and letters
    return formatted_text


# --- Together API Key ---
together_api_key = os.getenv("TOGETHER_API_KEY")
alpha_vantage_api_key = os.getenv("ALPHA_VANTAGE_API_KEY")

if not together_api_key or not alpha_vantage_api_key:
    st.error("Missing API keys. Please add them to Replit Secrets.")
else:
    # Display chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Chat input
    user_input = st.chat_input("Ask me anything...")

    if user_input:
        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })
        with st.chat_message("user"):
            st.markdown(user_input)

        # Check if the user's question is about a stock
        stock_question_keywords = [
            "stock", "stocks", "share", "share value", "shares", "performance",
            "price", "value", "AAPL", "MSFT", "TSLA", "performing?",
            "Apple", "Invest"
        ]

        if any(keyword in user_input.lower()
               for keyword in stock_question_keywords):
            print("Stock question detected")
            # Extract the stock symbol (e.g., AAPL, MSFT, TSLA) from the user's input
            symbol = user_input.split()[-1].upper()
            print("Symbol:", symbol)

            stock_details = fetch_stock_data(symbol, alpha_vantage_api_key)

            if stock_details:
                final_context = stock_details
                #  formatted_response = format_response(
                #      response_text)  # Format response
                # st.markdown(formatted_response)
                #st.session_state.messages.append({
                #    "role": "assistant",
                #    "content": response_text
                #})
            else:
                response_text = f"Sorry, I couldn't fetch data for the stock symbol {symbol}. Please check the symbol and try again."
                formatted_response = format_response(
                    response_text)  # Format response
                st.markdown(formatted_response)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": formatted_response
                })
        else:
            print("Non-stock question detected")
            # Search knowledge base first
            kb_context = find_relevant_chunk(user_input, knowledge_chunks)

            # Search user-uploaded document if available
            user_doc_context = ""
            if st.session_state.doc_chunks:
                print("Document chunks exist- FInding relevant chunk")
                user_doc_context = find_relevant_chunk(
                    user_input, st.session_state.doc_chunks)
                print("User doc context:", user_doc_context)
            # Final context = knowledge base + user document (if exists)
            #final_context = kb_context + "\n\n" + user_doc_context
            final_context = user_doc_context

        # Construct API call to Together.ai
        data = {
            "model":
            "mistralai/Mixtral-8x7B-Instruct-v0.1",
            "messages": [{
                "role":
                "system",
                "content":
                ("You are a professional finance assistant at J.P. Morgan Chase. "
                 "Your expertise includes personal finance, investment strategies, "
                 "financial products, and market analysis. Provide accurate and helpful financial insights."
                 )
            }, {
                "role":
                "user",
                "content":
                f"Use this context to help answer:\n{final_context}\n\nQuestion: {user_input}"
            }],
            "temperature":
            0.3
        }

        headers = {
            "Authorization": f"Bearer {together_api_key}",
            "Content-Type": "application/json"
        }

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                response = requests.post(
                    "https://api.together.xyz/v1/chat/completions",
                    headers=headers,
                    json=data)

                if response.status_code == 200:
                    answer = response.json(
                    )["choices"][0]["message"]["content"]
                    formatted_answer = format_response(
                        answer)  # Format the response
                    st.markdown(formatted_answer)
                    st.session_state.messages.append({
                        "role":
                        "assistant",
                        "content":
                        formatted_answer
                    })
                else:
                    st.error("❌ Failed to get a response. Please try again.")
