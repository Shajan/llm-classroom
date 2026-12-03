"""
Memory: two MySQL tables.

  messages - every chat turn, so a conversation can continue later
  facts    - things the agent chose to remember about the user (any chat)

Plain SQL, so students can see exactly what is stored:
  docker compose -f 5.2.Agent.Assistant/docker-compose.yml exec mysql mysql -uagent -pagent agent
"""
import pymysql


def connect():
    return pymysql.connect(host="localhost", user="agent", password="agent",
                           database="agent", autocommit=True)


def setup():
    """Create the tables the first time."""
    with connect() as db, db.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            chat_id VARCHAR(64), role VARCHAR(16), content MEDIUMTEXT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS facts (
            id INT AUTO_INCREMENT PRIMARY KEY, fact TEXT)""")


def save_message(chat_id, role, content):
    with connect() as db, db.cursor() as cur:
        cur.execute("INSERT INTO messages (chat_id, role, content) VALUES (%s, %s, %s)",
                    (chat_id, role, content))


def load_messages(chat_id):
    """The conversation so far, in the {"role", "content"} form the model takes."""
    with connect() as db, db.cursor() as cur:
        cur.execute("SELECT role, content FROM messages WHERE chat_id = %s ORDER BY id", (chat_id,))
        return [{"role": role, "content": content} for role, content in cur.fetchall()]


def save_fact(fact):
    if fact in load_facts():  # the model sometimes repeats a fact it already saved
        return
    with connect() as db, db.cursor() as cur:
        cur.execute("INSERT INTO facts (fact) VALUES (%s)", (fact,))


def load_facts():
    with connect() as db, db.cursor() as cur:
        cur.execute("SELECT fact FROM facts ORDER BY id")
        return [fact for (fact,) in cur.fetchall()]
