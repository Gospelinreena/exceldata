from flask import Flask, request, jsonify, render_template
import pandas as pd
import os
import psycopg2
import pymysql
import pymongo
import numpy as np
from werkzeug.utils import secure_filename
from config import Config

config = Config()
app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = config.UPLOAD_FOLDER
os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in config.ALLOWED_EXTENSIONS

def load_and_clean_file(file_path):
    if file_path.endswith('.csv'):
        try:
            df = pd.read_csv(file_path, encoding='utf-8')
        except UnicodeDecodeError:
            try:
                df = pd.read_csv(file_path, encoding='latin-1')
            except:
                df = pd.read_csv(file_path, encoding='ISO-8859-1')
    else:
        df = pd.read_excel(file_path)
    
    df.columns = [col.lower().replace(' ', '_') for col in df.columns]
    
    # Fill empty cells
    for col in df.columns:
        if df[col].dtype in ['int64', 'float64']:
            df[col] = df[col].fillna(0)
        else:
            df[col] = df[col].fillna('')
    
    return df

# ==================== POSTGRESQL ====================

def insert_to_postgres(df, table_name):
    conn = psycopg2.connect(**config.PG_CONFIG)
    cursor = conn.cursor()
    
    # Create table
    columns = []
    for col, dtype in df.dtypes.items():
        if dtype == 'int64':
            sql_type = 'INTEGER'
        elif dtype == 'float64':
            sql_type = 'DOUBLE PRECISION'
        else:
            sql_type = 'TEXT'
        columns.append(f'"{col}" {sql_type}')
    
    columns_sql = ', '.join(columns)
    create_sql = f"CREATE TABLE IF NOT EXISTS {table_name} (id SERIAL PRIMARY KEY, {columns_sql})"
    cursor.execute(create_sql)
    
    # Insert data
    data = []
    for _, row in df.iterrows():
        row_values = []
        for val in row:
            if val == '' or val is None:
                row_values.append(None)
            else:
                row_values.append(val)
        data.append(tuple(row_values))
    
    placeholders = ', '.join(['%s'] * len(df.columns))
    columns_names = ', '.join([f'"{col}"' for col in df.columns])
    insert_sql = f"INSERT INTO {table_name} ({columns_names}) VALUES ({placeholders})"
    cursor.executemany(insert_sql, data)
    
    conn.commit()
    cursor.close()
    conn.close()
    return len(df)

def list_postgres_tables():
    try:
        conn = psycopg2.connect(**config.PG_CONFIG)
        cursor = conn.cursor()
        cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
        tables = [t[0] for t in cursor.fetchall()]
        cursor.close()
        conn.close()
        return tables
    except:
        return []

def get_postgres_table_count(table_name):
    try:
        conn = psycopg2.connect(**config.PG_CONFIG)
        cursor = conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cursor.fetchone()[0]
        cursor.close()
        conn.close()
        return count
    except:
        return 0

def get_postgres_table_data(table_name, limit=100):
    try:
        conn = psycopg2.connect(**config.PG_CONFIG)
        df = pd.read_sql_query(f"SELECT * FROM {table_name} LIMIT {limit}", conn)
        conn.close()
        return df.to_dict(orient='records')
    except:
        return []

def delete_postgres_table(table_name):
    try:
        conn = psycopg2.connect(**config.PG_CONFIG)
        cursor = conn.cursor()
        cursor.execute(f"DROP TABLE IF EXISTS {table_name}")
        conn.commit()
        cursor.close()
        conn.close()
    except:
        pass

# ==================== MYSQL ====================

def insert_to_mysql(df, table_name):
    conn = pymysql.connect(**config.MYSQL_CONFIG)
    cursor = conn.cursor()
    
    # Create table
    columns = []
    for col, dtype in df.dtypes.items():
        if dtype == 'int64':
            sql_type = 'INT'
        elif dtype == 'float64':
            sql_type = 'FLOAT'
        else:
            sql_type = 'TEXT'
        columns.append(f'`{col}` {sql_type}')
    
    columns_sql = ', '.join(columns)
    create_sql = f"CREATE TABLE IF NOT EXISTS {table_name} (id INT AUTO_INCREMENT PRIMARY KEY, {columns_sql})"
    cursor.execute(create_sql)
    
    # Insert data
    data = []
    for _, row in df.iterrows():
        row_values = []
        for val in row:
            if val == '' or val is None:
                row_values.append(None)
            else:
                row_values.append(val)
        data.append(tuple(row_values))
    
    placeholders = ', '.join(['%s'] * len(df.columns))
    columns_names = ', '.join([f'`{col}`' for col in df.columns])
    insert_sql = f"INSERT INTO {table_name} ({columns_names}) VALUES ({placeholders})"
    cursor.executemany(insert_sql, data)
    
    conn.commit()
    cursor.close()
    conn.close()
    return len(df)

def list_mysql_tables():
    try:
        conn = pymysql.connect(**config.MYSQL_CONFIG)
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES")
        tables = [t[0] for t in cursor.fetchall()]
        cursor.close()
        conn.close()
        return tables
    except:
        return []

def get_mysql_table_count(table_name):
    try:
        conn = pymysql.connect(**config.MYSQL_CONFIG)
        cursor = conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cursor.fetchone()[0]
        cursor.close()
        conn.close()
        return count
    except:
        return 0

def get_mysql_table_data(table_name, limit=100):
    try:
        conn = pymysql.connect(**config.MYSQL_CONFIG)
        df = pd.read_sql_query(f"SELECT * FROM {table_name} LIMIT {limit}", conn)
        conn.close()
        return df.to_dict(orient='records')
    except:
        return []

def delete_mysql_table(table_name):
    try:
        conn = pymysql.connect(**config.MYSQL_CONFIG)
        cursor = conn.cursor()
        cursor.execute(f"DROP TABLE IF EXISTS {table_name}")
        conn.commit()
        cursor.close()
        conn.close()
    except:
        pass

# ==================== MONGODB ====================

def insert_to_mongodb(df, table_name):
    try:
        client = pymongo.MongoClient(config.MONGO_HOST, config.MONGO_PORT, serverSelectionTimeoutMS=5000)
        db = client[config.MONGO_DATABASE]
        collection = db[table_name]
        
        records = df.to_dict(orient='records')
        # Clean records
        for record in records:
            for key, value in list(record.items()):
                if pd.isna(value) or value == '':
                    record[key] = None
        
        result = collection.insert_many(records)
        client.close()
        return len(result.inserted_ids)
    except Exception as e:
        print(f"MongoDB error: {e}")
        return 0

def list_mongo_collections():
    try:
        client = pymongo.MongoClient(config.MONGO_HOST, config.MONGO_PORT, serverSelectionTimeoutMS=5000)
        db = client[config.MONGO_DATABASE]
        collections = db.list_collection_names()
        client.close()
        return collections
    except:
        return []

def get_mongo_collection_count(collection_name):
    try:
        client = pymongo.MongoClient(config.MONGO_HOST, config.MONGO_PORT, serverSelectionTimeoutMS=5000)
        db = client[config.MONGO_DATABASE]
        collection = db[collection_name]
        count = collection.count_documents({})
        client.close()
        return count
    except:
        return 0

def get_mongo_collection_data(collection_name, limit=100):
    try:
        client = pymongo.MongoClient(config.MONGO_HOST, config.MONGO_PORT, serverSelectionTimeoutMS=5000)
        db = client[config.MONGO_DATABASE]
        collection = db[collection_name]
        data = list(collection.find().limit(limit))
        for doc in data:
            doc['_id'] = str(doc['_id'])
        client.close()
        return data
    except:
        return []

def delete_mongo_collection(collection_name):
    try:
        client = pymongo.MongoClient(config.MONGO_HOST, config.MONGO_PORT, serverSelectionTimeoutMS=5000)
        db = client[config.MONGO_DATABASE]
        db.drop_collection(collection_name)
        client.close()
    except:
        pass

# ==================== API ENDPOINTS ====================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    database = request.form.get('databases', 'postgresql')
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'File type not allowed'}), 400
    
    table_name = request.form.get('table_name', None)
    
    filename = secure_filename(file.filename)
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(file_path)
    
    try:
        df = load_and_clean_file(file_path)
        
        if not table_name:
            table_name = filename.rsplit('.', 1)[0].lower()
        
        if database == 'postgresql':
            rows = insert_to_postgres(df, table_name)
            db_name = 'PostgreSQL'
        elif database == 'mysql':
            rows = insert_to_mysql(df, table_name)
            db_name = 'MySQL'
        elif database == 'mongodb':
            rows = insert_to_mongodb(df, table_name)
            db_name = 'MongoDB'
        else:
            return jsonify({'error': 'Invalid database choice'}), 400
        
        os.remove(file_path)
        
        return jsonify({
            'success': True,
            'database': db_name,
            'table_name': table_name,
            'rows': len(df),
            'columns': len(df.columns),
            'inserted': f'{rows} rows inserted'
        }), 200
        
    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        return jsonify({'error': str(e)}), 500

@app.route('/tables', methods=['GET'])
def list_tables():
    database = request.args.get('database', 'postgresql')
    
    try:
        if database == 'postgresql':
            tables = list_postgres_tables()
        elif database == 'mysql':
            tables = list_mysql_tables()
        elif database == 'mongodb':
            tables = list_mongo_collections()
        else:
            return jsonify({'error': 'Invalid database'}), 400
        
        return jsonify({'database': database, 'tables': tables})
    except Exception as e:
        return jsonify({'error': str(e), 'tables': []}), 500

@app.route('/tables/<name>/count', methods=['GET'])
def get_count(name):
    database = request.args.get('database', 'postgresql')
    
    try:
        if database == 'postgresql':
            count = get_postgres_table_count(name)
        elif database == 'mysql':
            count = get_mysql_table_count(name)
        elif database == 'mongodb':
            count = get_mongo_collection_count(name)
        else:
            return jsonify({'error': 'Invalid database'}), 400
        
        return jsonify({'table': name, 'database': database, 'rows': count})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/tables/<name>/data', methods=['GET'])
def get_data(name):
    database = request.args.get('database', 'postgresql')
    limit = request.args.get('limit', 100, type=int)
    
    try:
        if database == 'postgresql':
            data = get_postgres_table_data(name, limit)
        elif database == 'mysql':
            data = get_mysql_table_data(name, limit)
        elif database == 'mongodb':
            data = get_mongo_collection_data(name, limit)
        else:
            return jsonify({'error': 'Invalid database'}), 400
        
        return jsonify({'table': name, 'database': database, 'rows': len(data), 'data': data})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/tables/<name>', methods=['DELETE'])
def delete_table(name):
    database = request.args.get('database', 'postgresql')
    
    try:
        if database == 'postgresql':
            delete_postgres_table(name)
        elif database == 'mysql':
            delete_mysql_table(name)
        elif database == 'mongodb':
            delete_mongo_collection(name)
        else:
            return jsonify({'error': 'Invalid database'}), 400
        
        return jsonify({'success': True, 'deleted': name, 'database': database})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)