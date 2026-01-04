from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from chat.bot import EngineeringBot
import os

app = Flask(__name__)
CORS(app)
bot = None

def get_bot():
    global bot
    if bot is None:
        bot = EngineeringBot()
    return bot

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        user_input = data.get('message', '')
        
        if not user_input:
            return jsonify({'error': 'Message is required'}), 400
        
        bot = get_bot()
        response = bot.ask(user_input)
        
        return jsonify({'response': response})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy'})

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)

