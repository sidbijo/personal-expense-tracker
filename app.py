from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from models import db, Expense, Budget, Income
from datetime import datetime
from sqlalchemy import func

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///expenses.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = "supersecretkey"

db.init_app(app)

with app.app_context():
    db.create_all()

@app.route('/')
def index():
    expenses = Expense.query.all()
    budgets = Budget.query.all()
    incomes = Income.query.all()
    total_expenses = sum(exp.amount for exp in expenses)
    total_budget = sum(b.amount for b in budgets)
    total_income = sum(i.amount for i in incomes)
    return render_template('index.html', expenses=expenses,
                           total_expenses=total_expenses,
                           total_budget=total_budget,
                           total_income=total_income)

@app.route('/add', methods=['GET', 'POST'])
def add_expense():
    if request.method == 'POST':
        name = request.form['name']
        amount = float(request.form['amount'])
        category = request.form['category']
        date = datetime.strptime(request.form['date'], '%Y-%m-%d')
        new_expense = Expense(name=name, amount=amount, category=category, date=date)
        db.session.add(new_expense)
        db.session.commit()
        flash("Expense added successfully!")
        return redirect(url_for('index'))
    return render_template('add_expense.html')

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_expense(id):
    expense = Expense.query.get_or_404(id)
    if request.method == 'POST':
        expense.name = request.form['name']
        expense.amount = float(request.form['amount'])
        expense.category = request.form['category']
        expense.date = datetime.strptime(request.form['date'], '%Y-%m-%d')
        db.session.commit()
        flash("Expense updated successfully!")
        return redirect(url_for('index'))
    return render_template('edit_expense.html', expense=expense)

@app.route('/delete/<int:id>')
def delete_expense(id):
    expense = Expense.query.get_or_404(id)
    db.session.delete(expense)
    db.session.commit()
    flash("Expense deleted successfully!")
    return redirect(url_for('index'))

@app.route('/budgets', methods=['GET', 'POST'])
def budgets():
    if request.method == 'POST':
        category = request.form['category']
        amount = float(request.form['amount'])
        new_budget = Budget(category=category, amount=amount)
        db.session.add(new_budget)
        db.session.commit()
        flash("Budget added successfully!")
        return redirect(url_for('budgets'))
    budgets = Budget.query.all()
    return render_template('budgets.html', budgets=budgets)

@app.route('/incomes', methods=['GET', 'POST'])
def incomes():
    if request.method == 'POST':
        source = request.form['source']
        amount = float(request.form['amount'])
        new_income = Income(source=source, amount=amount)
        db.session.add(new_income)
        db.session.commit()
        flash("Income added successfully!")
        return redirect(url_for('incomes'))
    incomes = Income.query.all()
    return render_template('incomes.html', incomes=incomes)

@app.route('/api/monthly_expenses')
def api_monthly_expenses():
    months = int(request.args.get('months', 6))

    month_expr = func.strftime('%Y-%m', Expense.date).label('month')

    rows = (
        db.session.query(month_expr, func.sum(Expense.amount).label('expenses'))
        .group_by(month_expr)
        .order_by(month_expr)
        .all()
    )

    labels_all   = [m for m, _ in rows]
    expenses_all = [float(x or 0) for _, x in rows]

    # keep only last N months (safe if fewer exist)
    labels   = labels_all[-months:]
    expenses = expenses_all[-months:]

    # budget = sum of all Budget.amount (treated as monthly cap)
    total_budget = db.session.query(func.coalesce(func.sum(Budget.amount), 0.0)).scalar() or 0.0
    budget = [float(total_budget)] * len(labels)

    return jsonify({"labels": labels, "expenses": expenses, "budget": budget})


@app.route('/api/category_breakdown')
def api_category_breakdown():
    month_param = request.args.get('month', None)
    month_expr = func.strftime('%Y-%m', Expense.date).label('month')

    if not month_param:
        latest = db.session.query(month_expr).order_by(month_expr.desc()).limit(1).scalar()
        month_param = latest

    q = (
        db.session.query(Expense.category, func.sum(Expense.amount).label('spend'))
        .filter(month_expr == month_param)
        .group_by(Expense.category)
        .order_by(func.sum(Expense.amount).desc())
    )

    rows = q.all()
    labels = [cat for cat, _ in rows]
    values = [float(spend or 0) for _, spend in rows]

    return jsonify({"month": month_param, "labels": labels, "values": values})

if __name__ == "__main__":
    print(">>> starting Expense Tracker on http://127.0.0.1:5000")
    app.run(debug=True, host="127.0.0.1", port=5000)
