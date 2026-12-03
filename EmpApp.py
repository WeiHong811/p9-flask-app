import os
import uuid
import boto3
import pymysql
from flask import Flask, render_template, request
from werkzeug.utils import secure_filename

app = Flask(__name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db_connection():
    return pymysql.connect(
        host=os.environ['DB_HOST'],
        user=os.environ['DB_USER'],
        password=os.environ['DB_PASSWORD'],
        database=os.environ['DB_NAME'],
        port=int(os.getenv('DB_PORT', 3306)),
        cursorclass=pymysql.cursors.DictCursor
    )

@app.route("/", methods=['GET'])
def home():
    return render_template('AddEmp.html')

@app.route("/about", methods=['GET'])
def about():
    return render_template('AddEmp.html')

@app.route("/addemp", methods=['POST'])
def add_emp():
    emp_id = request.form.get('emp_id', '').strip()
    first_name = request.form.get('first_name', '').strip()
    last_name = request.form.get('last_name', '').strip()
    pri_skill = request.form.get('pri_skill', '').strip()
    location = request.form.get('location', '').strip()
    emp_image = request.files.get('emp_image_file')

    if not all([emp_id, first_name, last_name, pri_skill, location]):
        return "Error: All text fields are required.", 400

    if not emp_image or emp_image.filename == '':
        return "Error: Please select an employee image file.", 400

    if not allowed_file(emp_image.filename):
        return "Error: Invalid file type. Only PNG, JPG, JPEG, and GIF are allowed.", 400

    safe_name = secure_filename(emp_image.filename)
    image_key = f"employees/emp-{emp_id}-{uuid.uuid4().hex[:8]}-{safe_name}"
    bucket_name = os.environ['S3_BUCKET']
    region_name = os.getenv('AWS_REGION', 'us-east-1')

    s3 = boto3.client('s3', region_name=region_name)
    conn = None

    try:
        s3.upload_fileobj(
            emp_image,
            bucket_name,
            image_key,
            ExtraArgs={'ContentType': emp_image.content_type or 'application/octet-stream'}
        )

        conn = get_db_connection()
        with conn.cursor() as cursor:
            sql = """
                INSERT INTO employee (emp_id, first_name, last_name, pri_skill, location, image_key)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (int(emp_id), first_name, last_name, pri_skill, location, image_key))
        conn.commit()

    except Exception as e:
        try:
            s3.delete_object(Bucket=bucket_name, Key=image_key)
        except Exception:
            pass
        app.logger.error("Submission failed: %s", type(e).__name__)
        return "Error: Could not save employee record. Check database and S3 configuration.", 500
    finally:
        if conn:
            conn.close()

    full_name = f"{first_name} {last_name}"
    return render_template('AddEmpOutput.html', name=full_name, emp_id=emp_id, image_key=image_key)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, debug=False)
