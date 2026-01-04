from chat.bot import EngineeringBot

def run_chat():
    bot = EngineeringBot()
    print("--- Engineering Knowledge Graph Chat ---")
    print("Ask me: 'Who owns the payments-db?' or 'What is the blast radius of auth-service?'")
    print("(Type 'exit' to quit)")
    
    while True:
        user_input = input("\nYou: ")
        if user_input.lower() in ['exit', 'quit']:
            break
            
        try:
            answer = bot.ask(user_input)
            print(f"Bot: {answer}")
        except Exception as e:
            print(f"Error: {e}")

    bot.close()

if __name__ == "__main__":
    run_chat()