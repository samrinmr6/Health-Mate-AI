from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import random
from flask_migrate import Migrate
from flask import jsonify
from datetime import date
from datetime import datetime
from datetime import timedelta

app = Flask(__name__)
app.secret_key = "secret457"

# ---------------- CONFIG ----------------
app.config['SESSION_PERMANENT'] = False
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db?timeout=30'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
migrate = Migrate(app, db)

# ---------------- DATABASE MODEL ----------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    age = db.Column(db.Integer)
    gender = db.Column(db.String(10))
    height = db.Column(db.Float)
    weight = db.Column(db.Float)
    bmi = db.Column(db.Float)
    suggested_goal = db.Column(db.String(20))
    profile_completed = db.Column(db.Boolean, default=False)
    selected_goal = db.Column(db.String(20))
    timeline_days = db.Column(db.Integer)
    avatar_name = db.Column(db.String(100))
    avatar_img = db.Column(db.String(200))
    current_streak = db.Column(db.Integer, default=0)
    last_activity_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class UserActivity(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    date = db.Column(db.Date, default=date.today)

    calories_consumed = db.Column(db.Integer, default=0)
    calories_target = db.Column(db.Integer, default=0)

    workout_minutes = db.Column(db.Integer, default=0)
    water_intake = db.Column(db.Integer, default=0)

    weight_logged = db.Column(db.Float)

    chatbot_messages = db.Column(db.Integer, default=0)

    goal_progress_percent = db.Column(db.Integer, default=0)

    performance_score = db.Column(db.Integer, default=0)
    exercise_points = db.Column(db.Integer, default=0)
    completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class UserPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    plan_name = db.Column(db.String(100))
    duration_weeks = db.Column(db.Integer)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(20))  # Active / Completed / Cancelled

class LoginHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    login_time = db.Column(db.DateTime, default=datetime.utcnow)


class SiteVisit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    visit_time = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(100))

class VisitLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ip_address = db.Column(db.String(100))
    visited_at = db.Column(db.DateTime, default=datetime.utcnow)


# ---------------- HELPER FUNCTIONS ----------------

def get_current_user():
    if 'user_id' not in session:
        return None
    return db.session.get(User, session['user_id'])


def login_required():
    user = get_current_user()
    if not user:
        return redirect(url_for('login'))
    return None


def get_allowed_goal(user):
    if not user or not user.bmi:
        return None

    if user.bmi < 18.5:
        return "gain"
    elif user.bmi < 25:
        return "maintain"
    else:
        return "loss"

def get_today_activity(user_id):
    today = date.today()

    activity = UserActivity.query.filter_by(
        user_id=user_id,
        date=today
    ).first()

    if not activity:
        activity = UserActivity(
            user_id=user_id,
            date=today
        )
        db.session.add(activity)
        db.session.commit()

    return activity

def calculate_performance(activity):
    score = 0

    if activity.calories_target > 0:
        percent = (activity.calories_consumed / activity.calories_target) * 100
        if 90 <= percent <= 110:
            score += 40

    if activity.workout_minutes >= 30:
        score += 30

    if activity.water_intake >= 2000:
        score += 20

    if activity.chatbot_messages > 0:
        score += 10

    activity.performance_score = score
    db.session.commit()

def get_active_plan(user_id):

    return UserPlan.query.filter_by(
        user_id=user_id,
        status="Active"
    ).first()

def check_plan_completion(user_id):
    plan = UserPlan.query.filter_by(user_id=user_id, status="Active").first()

    if plan:
        if datetime.now().date() > plan.end_date:
            plan.status = "completed"
            db.session.commit()

# ---------------- ROUTES ----------------

@app.before_request
def track_visit():
    if request.endpoint != 'static':
        visit = VisitLog(ip_address=request.remote_addr)
        db.session.add(visit)
        db.session.commit()
        
@app.route('/')
def splash():
    if get_current_user():
        return redirect(url_for('home'))
    return render_template('splash.html')


# ---------- SIGNUP ----------
@app.route('/signup', methods=['GET', 'POST'])
@app.route('/register', methods=['GET', 'POST'])
def signup():

    if get_current_user():
        return redirect(url_for('home'))

    if request.method == 'POST':

        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        # ---------- VALIDATIONS ----------
        if not username or not email or not password:
            flash("Please fill all fields.")
            return redirect(url_for('signup'))

        if password != confirm_password:
            flash("Passwords do not match.")
            return redirect(url_for('signup'))

        user_exists = User.query.filter_by(email=email).first()

        if user_exists:
            flash("Email already registered.")
            return redirect(url_for('signup'))

        try:
            hashed_pw = generate_password_hash(password)

            new_user = User(
                name=username,
                email=email,
                password=hashed_pw
            )

            db.session.add(new_user)
            db.session.commit()

            session.clear()
            session['user_id'] = new_user.id

            return redirect(url_for('home'))

        except Exception:
            db.session.rollback()
            flash("Error creating account.")
            return redirect(url_for('signup'))

    return render_template('register.html')



# ---------- LOGIN ----------
@app.route('/login', methods=['GET', 'POST'])
def login():

    if get_current_user():
        return redirect(url_for('home'))

    if request.method == 'POST':

        email = request.form.get('email','').strip().lower()
        password = request.form.get('password','')

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            session.clear()
            session['user_id'] = user.id

            login_record = LoginHistory(user_id=user.id)
            db.session.add(login_record)
            db.session.commit()
            return redirect(url_for('home'))

        flash("Invalid email or password")
        return redirect(url_for('login'))

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ---------- HOME ----------
@app.route('/home')
def home():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()
    check_plan_completion(user.id)
    activity = get_today_activity(user.id)

    active_plan = get_active_plan(user.id)
    streak = 0
    activities = []

    if active_plan:
       activities = UserActivity.query.filter(
        UserActivity.user_id == user.id,
        UserActivity.date >= active_plan.start_date
       ).order_by(UserActivity.date.asc()).all()

    current_day = date.today()

    for a in reversed(activities):
        if a.date == current_day:
            streak += 1
            current_day -= timedelta(days=1)
        else:
            break

    # Daily quote
    quotes = [
        "Your body hears everything your mind says.",
        "Small steps today create big changes tomorrow.",
        "Consistency beats motivation every time.",
        "Train your mind, your body will follow.",
        "Your health is an investment, not an expense."
    ]

    random.seed(date.today().toordinal())
    daily_quote = random.choice(quotes)

    recommended_goal = get_allowed_goal(user) if user.profile_completed else None
    timeline_set = bool(user.timeline_days)
    

    return render_template(
        "home.html",
        profile_completed=user.profile_completed,
        recommended_goal=recommended_goal,
        timeline_set=timeline_set,
        daily_quote=daily_quote,
        today_score=activity.performance_score,
        today_calories=activity.calories_consumed,
        today_workout=activity.workout_minutes,
        today_water=activity.water_intake,
        streak_days=streak,
        active_plan=active_plan
    )


# ---------- PROFILE ----------
@app.route('/profile', methods=['GET', 'POST'])
def profile():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()

    # ✅ ADD THIS (your quotes list)
    quotes = [
        "Your body is the only house you have to live in. Build it strong.",
        "Discipline is the bridge between goals and accomplishment.",
        "Small steps every day lead to massive results over time.",
        "A healthy outside starts from a healthy inside.",
        "Motivation gets you started; habit keeps you going.",
        "Success is what you do repeatedly. Excellence is a habit.",
        "Take care of your body. It's the only one you've got.",
        "The only bad workout is the one that didn't happen.",
        "Fitness is not a destination, it is a way of life.",
        "Strength does not come from winning. It comes from struggles.",
        "Eat for the body you want, not the body you have.",
        "The best time to start was yesterday. The second best time is now."
    ]

    if request.method == 'POST':

        user.name = request.form.get('name')
        user.age = int(request.form.get('age'))
        user.gender = request.form.get('gender')
        user.height = float(request.form.get('height'))
        user.weight = float(request.form.get('weight'))

        height_m = user.height / 100
        user.bmi = round(user.weight / (height_m ** 2), 1)

        if user.bmi < 18.5:
            user.suggested_goal = "Weight Gain"
        elif user.bmi < 25:
            user.suggested_goal = "Maintain"
        else:
            user.suggested_goal = "Weight Loss"

        user.profile_completed = True

        db.session.commit()

        activity = get_today_activity(user.id)
        activity.weight_logged = user.weight
        db.session.commit()
        return redirect(url_for('home'))

    return render_template(
        "profile.html",
        user=user,
        daily_quote=random.choice(quotes)  # ✅ now works
    )



@app.route("/save_avatar", methods=["POST"])
def save_avatar():

    user = get_current_user()

    data = request.get_json()

    user.avatar_name = data.get("name")
    user.avatar_img = data.get("img")

    db.session.commit()

    return jsonify({"status": "success"})


@app.route("/avatar_lab")
def avatar_lab():

    user = get_current_user()

    has_avatar = True if user.avatar_img else False

    if user.avatar_img:
        has_avatar = True

    return render_template(
    "avatar_lab.html",
    has_avatar=True if user.avatar_img else False,
    avatar_name=user.avatar_name,
    avatar_img=user.avatar_img
)


@app.route('/admin')
def admin():

    total_users = User.query.count()
    total_logins = LoginHistory.query.count()
    total_visits = VisitLog.query.count()

    successful_users = UserPlan.query.filter(
        db.func.lower(UserPlan.status) == "completed"
    ).count()

    active_plans = UserPlan.query.filter(
        db.func.lower(UserPlan.status) == "active"
    ).count()

    users = User.query.order_by(User.created_at.desc()).all()

    # ✅ Attach plan_status directly to user object
    for user in users:
        latest_plan = UserPlan.query.filter_by(
            user_id=user.id
        ).order_by(UserPlan.start_date.desc()).first()

        if latest_plan:
            user.plan_status = latest_plan.status
        else:
            user.plan_status = "No Plan"

    # 📈 USER GROWTH DATA
    last_7_days = []
    user_counts = []

    for i in range(6, -1, -1):
        day = date.today() - timedelta(days=i)

        count = User.query.filter(
            db.func.date(User.created_at) <= day
        ).count()

        last_7_days.append(day.strftime("%d %b"))
        user_counts.append(count)

    conversion_rate = round(
        (successful_users / total_users) * 100, 2
    ) if total_users > 0 else 0

    return render_template(
        "admin.html",
        total_users=total_users,
        total_logins=total_logins,
        total_visits=total_visits,
        successful_users=successful_users,
        active_plans=active_plans,
        conversion_rate=conversion_rate,
        growth_labels=last_7_days,
        growth_data=user_counts,
        users=users
    )


@app.route('/gain')
def gain():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()

    # 👇 CHANGE THIS PART
    if user.avatar_img:
        avatar_url = user.avatar_img
    else:
        avatar_url = "default_avatar.png"

    avatar_name = user.avatar_name if user.avatar_name else "Core AI"

    return render_template(
        'gain.html',
        avatar_url=avatar_url,
        user_name=user.name,
        avatar_name=avatar_name
    )

@app.route('/loss')
def loss():    
    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()

    # 👇 CHANGE THIS PART
    if user.avatar_img:
        avatar_url = user.avatar_img
    else:
        avatar_url = "default_avatar.png"

    avatar_name = user.avatar_name if user.avatar_name else "Core AI"

    return render_template(
        'loss.html',
        avatar_url=avatar_url,
        user_name=user.name,
        avatar_name=avatar_name
    )

@app.route('/maintain')
def maintain():

    # ✅ LOGIN CHECK
    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    # ✅ GET USER
    user = get_current_user()

    # ✅ BUILD AVATAR URL CORRECTLY
    if user.avatar_img:

        # IMPORTANT:
        # avatar_img must be like:
        # "assets/avatar_2.png"
        avatar_url = user.avatar_img


    else:
        avatar_url = url_for('static', filename='images/default_avatar.png')

    # ✅ CACHE BREAKER (forces browser refresh)
    import time
    avatar_url = avatar_url + "?v=" + str(int(time.time()))

    # ✅ AVATAR NAME
    avatar_name = user.avatar_name if user.avatar_name else "AI Core"

    return render_template(
        'maintain.html',
        avatar_url=avatar_url,
        user_name=user.name,
        avatar_name=avatar_name
    )



@app.route('/timeline', methods=['GET', 'POST'])
def timeline():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()

    # Save goal from URL
    goal = request.args.get('goal')
    if goal:
        user.selected_goal = goal
        db.session.commit()

    if request.method == 'POST':

        timeline_value = request.form.get('timeline')

        if timeline_value:

            timeline_days = int(timeline_value)
            user.timeline_days = timeline_days

            # Calculate dates
            start = date.today()
            end = start + timedelta(days=timeline_days)

            # Determine plan name
            if user.selected_goal == "gain":
                plan_name = "Weight Gain Program"
            elif user.selected_goal == "loss":
                plan_name = "Weight Loss Program"
            else:
                plan_name = "Maintenance Program"

            # Optional: close previous active plan
            active_plan = UserPlan.query.filter_by(
                user_id=user.id,
                status="Active"
            ).first()

            if active_plan:
                active_plan.status = "Completed"

            # Create new plan
            new_plan = UserPlan(
                user_id=user.id,
                plan_name=plan_name,
                duration_weeks=max(1, timeline_days // 7),
                start_date=start,
                end_date=end,
                status="Active"
            )

            db.session.add(new_plan)
            db.session.commit()

            print("Plan created successfully!")

        return redirect(url_for('home'))

    return render_template('timeline.html')

@app.route('/diet/gain')
def gain_diet():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()
    activity = get_today_activity(user.id)
    activity.calories_target = 2500   # example, dynamic later
    calculate_performance(activity)
    db.session.commit()

    active_plan = get_active_plan(user.id)

    if not active_plan:
      flash("Your plan has completed. Please start a new plan.")
      return redirect(url_for('home'))
  
    diet_locked = activity.completed
    return render_template('gain_diet.html', diet_locked=diet_locked, activity=activity)




@app.route('/diet/loss')
def loss_diet():  # <--- Flask looks for THIS name
    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()
    activity = get_today_activity(user.id)
    activity.calories_target = 2500   # example, dynamic later
    calculate_performance(activity)
    db.session.commit()

    active_plan = get_active_plan(user.id)

    if not active_plan:
      flash("Your plan has completed. Please start a new plan.")
      return redirect(url_for('home'))

    diet_locked = activity.completed

    return render_template('loss_diet.html', diet_locked=diet_locked, activity=activity)

@app.route('/diet/maintain')
def maintain_diet():  # <--- Flask looks for THIS name
    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()
    activity = get_today_activity(user.id)
    activity.calories_target = 2500   # example, dynamic later
    calculate_performance(activity)
    db.session.commit()

    active_plan = get_active_plan(user.id)

    if not active_plan:
      flash("Your plan has completed. Please start a new plan.")
      return redirect(url_for('home'))

    diet_locked = activity.completed

    return render_template('maintain_diet.html', diet_locked=diet_locked, activity=activity)



@app.route('/complete_day', methods=['POST'])
def complete_day():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()
    activity = get_today_activity(user.id)

    data = request.get_json()

    activity.calories_consumed = data.get("calories", 0)
    activity.workout_minutes = data.get("workout_minutes", 0)

    # NEW: exercise points
    activity.exercise_points = activity.workout_minutes
    activity.completed = True
    calculate_performance(activity)

    db.session.commit()

    return jsonify({
        "status": "success",
        "calories": activity.calories_consumed,
        "workout": activity.workout_minutes,
        "points": activity.exercise_points,
        "score": activity.performance_score
    })

@app.route('/chatbot')
def chatbot():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()

    return render_template('chatbot.html')

@app.route('/chat', methods=['POST'])
def chat():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    data = request.get_json()
    user_message = data.get("message")

    user = get_current_user()
    activity = get_today_activity(user.id)
    activity.chatbot_messages += 1
    calculate_performance(activity)
    reply = f"I understand: {user_message}"

    return jsonify({"reply": reply})


@app.route('/log_today', methods=['POST'])
def log_today():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()
    activity = get_today_activity(user.id)

    activity.calories_consumed = int(request.form.get('calories', 0))
    activity.workout_minutes = int(request.form.get('workout', 0))
    activity.water_intake = int(request.form.get('water', 0))

    calculate_performance(activity)

    db.session.commit()

    return redirect(url_for('home'))

@app.route('/performance')
def performance():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user = get_current_user()
    check_plan_completion(user.id)
    active_plan = get_active_plan(user.id)

    if not active_plan:
    # check if user ever created a plan
        has_plan = UserPlan.query.filter_by(user_id=user.id).first()

        if not has_plan:
            flash("Start your plan to begin your fitness journey.")
        else:
            flash("Your previous plan is completed. Start a new plan.")

        return redirect(url_for('home'))
        

    activity = get_today_activity(user.id)

    activities = UserActivity.query.filter(
        UserActivity.user_id == user.id,
        UserActivity.date >= active_plan.start_date
    ).order_by(UserActivity.date.asc()).all()
    # If no activity yet → send empty safe data
    if not activities:
        return render_template(
            "performance.html",
            user=user,
            streak_days=0,
            total_days=0,
            xp_points=0,
            level="Beginner",
            dates=[],
            scores=[],
            calories=[],
            workouts=[],
            weights=[]
            
        )
        

    # -----------------------
    # 🔥 Calculate streak
    # -----------------------
    streak = 0
    current_day = date.today()

    for a in reversed(activities):
        if a.date == current_day:
            streak += 1
            current_day -= timedelta(days=1)
        else:
            break

    # -----------------------
    # 📊 Extract history safely
    # -----------------------
    dates = [
        a.date.strftime("%d %b") if a.date else ""
        for a in activities
    ]

    scores = [
        (a.performance_score or 0)
        for a in activities
    ]

    calories = [
        (a.calories_consumed or 0)
        for a in activities
    ]

    workouts = [
        (a.workout_minutes or 0)
        for a in activities
    ]

    weights = [
        (a.weight_logged or 0)
        for a in activities
    ]

    # -----------------------
    # 💪 XP System
    # -----------------------
    xp_points = sum(scores)

    # 🎖 Level Logic
    if xp_points < 100:
        level = "Beginner"
    elif xp_points < 300:
        level = "Intermediate"
    else:
        level = "Elite"

    for a in activities:
      calculate_performance(a)

    return render_template(
        "performance.html",
        user=user,
        streak_days=streak,
        total_days=len(activities),
        xp_points=xp_points,
        level=level,
        dates=dates,
        scores=scores,
        calories=calories,
        workouts=workouts,
        weights=weights
    )

@app.route('/about')
def about():
    return render_template("about.html")

from datetime import date

@app.route('/update_plan_status')
def update_plan_status():

    user_id = session['user_id']

    plans = UserPlan.query.filter_by(user_id=user_id, status="Active").all()

    for plan in plans:
        if plan.end_date <= date.today():
            plan.status = "Completed"

    db.session.commit()

    return redirect(url_for('history'))

# ---------------- HISTORY PAGE ----------------
@app.route('/history')
def history():

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    user_id = session['user_id']
    plans = UserPlan.query.filter_by(user_id=user_id).order_by(UserPlan.start_date.desc()).all()

    return render_template('history.html', plans=plans)


# ---------------- DELETE PLAN ----------------
@app.route('/delete_plan/<int:plan_id>')
def delete_plan(plan_id):

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    plan = UserPlan.query.filter_by(
    id=plan_id,
    user_id=session['user_id']
).first_or_404()
    db.session.delete(plan)
    db.session.commit()

    flash("Plan deleted successfully!")
    return redirect(url_for('history'))


# ---------------- EDIT PLAN ----------------
@app.route('/edit_plan/<int:plan_id>', methods=['GET', 'POST'])
def edit_plan(plan_id):

    redirect_login = login_required()
    if redirect_login:
        return redirect_login

    plan = UserPlan.query.get_or_404(plan_id)

    if request.method == 'POST':
        plan.plan_name = request.form['plan_name']
        plan.duration_weeks = request.form['duration']
        plan.status = request.form['status']
        db.session.commit()

        flash("Plan updated successfully!")
        return redirect(url_for('history'))

    return render_template('edit_plan.html', plan=plan)
    
# ---------- DB INIT ----------
with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True)
