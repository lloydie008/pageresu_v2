from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, make_response
from flask_login import login_required, current_user
from functools import wraps
from app import db
from models import User, Division, Contestant, Category, Round, RoundCategory, RoundParticipation, Judge, Score, AuditLog
from werkzeug.security import generate_password_hash
from utils import export_to_pdf, export_to_csv, calculate_round_results, advance_contestants
import json
from datetime import datetime

admin_bp = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access required.', 'error')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    # Get current statistics
    total_contestants = Contestant.query.filter_by(is_active=True).count()
    total_judges = User.query.filter_by(role='judge', is_active=True).count()
    active_rounds = Round.query.filter_by(is_active=True).count()
    
    # Get recent activity
    recent_scores = Score.query.filter_by(is_submitted=True).order_by(Score.submitted_at.desc()).limit(10).all()
    
    return render_template('admin/dashboard.html',
                         total_contestants=total_contestants,
                         total_judges=total_judges,
                         active_rounds=active_rounds,
                         recent_scores=recent_scores)

@admin_bp.route('/divisions')
@login_required
@admin_required
def divisions():
    divisions = Division.query.order_by(Division.name).all()
    return render_template('admin/divisions.html', divisions=divisions)

@admin_bp.route('/divisions/create', methods=['POST'])
@login_required
@admin_required
def create_division():
    name = request.form.get('name')
    description = request.form.get('description', '')
    
    if not name:
        flash('Division name is required.', 'error')
        return redirect(url_for('admin.divisions'))
    
    # Check if division already exists
    if Division.query.filter_by(name=name).first():
        flash('Division with this name already exists.', 'error')
        return redirect(url_for('admin.divisions'))
    
    division = Division(name=name, description=description)
    db.session.add(division)
    db.session.commit()
    
    flash(f'Division "{name}" created successfully.', 'success')
    return redirect(url_for('admin.divisions'))

@admin_bp.route('/contestants')
@login_required
@admin_required
def contestants():
    division_id = request.args.get('division_id', type=int)
    divisions = Division.query.filter_by(is_active=True).order_by(Division.name).all()
    
    if division_id:
        contestants = Contestant.query.filter_by(division_id=division_id, is_active=True).order_by(Contestant.number).all()
        selected_division = Division.query.get(division_id)
    else:
        contestants = Contestant.query.filter_by(is_active=True).order_by(Contestant.division_id, Contestant.number).all()
        selected_division = None
    
    return render_template('admin/contestants.html', 
                         contestants=contestants, 
                         divisions=divisions,
                         selected_division=selected_division)

@admin_bp.route('/contestants/create', methods=['POST'])
@login_required
@admin_required
def create_contestant():
    name = request.form.get('name')
    division_id = request.form.get('division_id', type=int)
    photo_url = request.form.get('photo_url', '')
    
    if not name or not division_id:
        flash('Name and division are required.', 'error')
        return redirect(url_for('admin.contestants'))
    
    # Get next contestant number for this division
    last_contestant = Contestant.query.filter_by(division_id=division_id).order_by(Contestant.number.desc()).first()
    next_number = (last_contestant.number + 1) if last_contestant else 1
    
    contestant = Contestant(
        name=name,
        division_id=division_id,
        number=next_number,
        photo_url=photo_url if photo_url else None
    )
    
    db.session.add(contestant)
    db.session.commit()
    
    flash(f'Contestant "{name}" added as #{next_number}.', 'success')
    return redirect(url_for('admin.contestants', division_id=division_id))

@admin_bp.route('/categories')
@login_required
@admin_required
def categories():
    categories = Category.query.filter_by(is_active=True).order_by(Category.order, Category.name).all()
    return render_template('admin/categories.html', categories=categories)

@admin_bp.route('/categories/create', methods=['POST'])
@login_required
@admin_required
def create_category():
    name = request.form.get('name')
    description = request.form.get('description', '')
    weight = request.form.get('weight', 1.0, type=float)
    criteria = request.form.get('criteria', '')
    
    if not name:
        flash('Category name is required.', 'error')
        return redirect(url_for('admin.categories'))
    
    # Get next order number
    last_category = Category.query.order_by(Category.order.desc()).first()
    next_order = (last_category.order + 1) if last_category else 1
    
    category = Category(
        name=name,
        description=description,
        weight=weight / 100.0,  # Convert percentage to decimal
        criteria=criteria,
        order=next_order
    )
    
    db.session.add(category)
    db.session.commit()
    
    flash(f'Category "{name}" created successfully.', 'success')
    return redirect(url_for('admin.categories'))

@admin_bp.route('/rounds')
@login_required
@admin_required
def rounds():
    rounds = Round.query.order_by(Round.round_number).all()
    categories = Category.query.filter_by(is_active=True).order_by(Category.order).all()
    return render_template('admin/rounds.html', rounds=rounds, categories=categories)

@admin_bp.route('/rounds/create', methods=['POST'])
@login_required
@admin_required
def create_round():
    name = request.form.get('name')
    description = request.form.get('description', '')
    top_n_advance = request.form.get('top_n_advance', type=int)
    category_ids = request.form.getlist('category_ids', type=int)
    
    if not name:
        flash('Round name is required.', 'error')
        return redirect(url_for('admin.rounds'))
    
    # Get next round number
    last_round = Round.query.order_by(Round.round_number.desc()).first()
    next_number = (last_round.round_number + 1) if last_round else 1
    
    round_obj = Round(
        name=name,
        description=description,
        round_number=next_number,
        top_n_advance=top_n_advance
    )
    
    db.session.add(round_obj)
    db.session.commit()
    
    # Add categories to round
    for category_id in category_ids:
        round_category = RoundCategory(round_id=round_obj.id, category_id=category_id)
        db.session.add(round_category)
    
    db.session.commit()
    
    flash(f'Round "{name}" created successfully.', 'success')
    return redirect(url_for('admin.rounds'))

@admin_bp.route('/rounds/<int:round_id>/activate', methods=['POST'])
@login_required
@admin_required
def activate_round(round_id):
    round_obj = Round.query.get_or_404(round_id)
    round_obj.is_active = True
    
    # Add all active contestants to this round if it's the first round
    if round_obj.round_number == 1:
        contestants = Contestant.query.filter_by(is_active=True).all()
        for contestant in contestants:
            participation = RoundParticipation(
                round_id=round_obj.id,
                contestant_id=contestant.id,
                advanced_from_previous=True
            )
            db.session.add(participation)
    
    db.session.commit()
    
    flash(f'Round "{round_obj.name}" activated successfully.', 'success')
    return redirect(url_for('admin.rounds'))

@admin_bp.route('/rounds/<int:round_id>/lock', methods=['POST'])
@login_required
@admin_required
def lock_round(round_id):
    round_obj = Round.query.get_or_404(round_id)
    round_obj.is_locked = True
    
    # Lock all round categories
    for round_category in round_obj.round_categories:
        round_category.is_locked = True
    
    db.session.commit()
    
    flash(f'Round "{round_obj.name}" locked successfully.', 'success')
    return redirect(url_for('admin.rounds'))

@admin_bp.route('/rounds/<int:round_id>/complete', methods=['POST'])
@login_required
@admin_required
def complete_round(round_id):
    round_obj = Round.query.get_or_404(round_id)
    
    # Calculate results
    calculate_round_results(round_id)
    
    # Advance contestants if specified
    if round_obj.top_n_advance:
        advance_contestants(round_id, round_obj.top_n_advance)
    
    round_obj.is_completed = True
    round_obj.is_locked = True
    db.session.commit()
    
    flash(f'Round "{round_obj.name}" completed successfully.', 'success')
    return redirect(url_for('admin.rounds'))

@admin_bp.route('/judges')
@login_required
@admin_required
def judges():
    judges = User.query.filter_by(role='judge').order_by(User.username).all()
    return render_template('admin/judges.html', judges=judges)

@admin_bp.route('/judges/create', methods=['POST'])
@login_required
@admin_required
def create_judge():
    username = request.form.get('username')
    email = request.form.get('email')
    password = request.form.get('password')
    first_name = request.form.get('first_name', '')
    last_name = request.form.get('last_name', '')
    
    if not username or not email or not password:
        flash('Username, email, and password are required.', 'error')
        return redirect(url_for('admin.judges'))
    
    # Check if user already exists
    if User.query.filter_by(username=username).first():
        flash('Username already exists.', 'error')
        return redirect(url_for('admin.judges'))
    
    if User.query.filter_by(email=email).first():
        flash('Email already exists.', 'error')
        return redirect(url_for('admin.judges'))
    
    user = User(
        username=username,
        email=email,
        password_hash=generate_password_hash(password),
        role='judge'
    )
    
    db.session.add(user)
    db.session.commit()
    
    # Create judge profile
    if first_name or last_name:
        judge_profile = Judge(
            user_id=user.id,
            first_name=first_name,
            last_name=last_name
        )
        db.session.add(judge_profile)
        db.session.commit()
    
    flash(f'Judge "{username}" created successfully.', 'success')
    return redirect(url_for('admin.judges'))

@admin_bp.route('/results')
@login_required
@admin_required
def results():
    round_id = request.args.get('round_id', type=int)
    division_id = request.args.get('division_id', type=int)
    
    rounds = Round.query.order_by(Round.round_number).all()
    divisions = Division.query.filter_by(is_active=True).order_by(Division.name).all()
    
    results = []
    overall_winners = []
    division_rankings = {}
    category_division_rankings = {}
    
    if round_id:
        selected_round = Round.query.get(round_id)
        
        # Get overall results for the round
        participations = RoundParticipation.query.filter_by(round_id=round_id).join(Contestant).order_by(RoundParticipation.rank).all()
        
        if division_id:
            participations = [p for p in participations if p.contestant.division_id == division_id]
        
        results = participations
        
        # Calculate overall winners (top 3 across all divisions)
        if participations:
            overall_winners = participations[:3]
        
        # Calculate division rankings (ranking within each division)
        all_participations = RoundParticipation.query.filter_by(round_id=round_id).join(Contestant).all()
        
        # Group by division and rank within division by total score
        division_data = {}
        for participation in all_participations:
            div_id = participation.contestant.division_id
            div_name = participation.contestant.division.name
            if div_id not in division_data:
                division_data[div_id] = {
                    'name': div_name,
                    'contestants': []
                }
            division_data[div_id]['contestants'].append(participation)
        
        # Sort contestants within each division by total score and assign division rank
        for div_id, div_data in division_data.items():
            div_data['contestants'].sort(key=lambda x: x.total_score or 0, reverse=True)
            for idx, contestant in enumerate(div_data['contestants']):
                contestant.division_rank = idx + 1
            
            # Store in division_rankings for template
            division_rankings[div_id] = {
                'name': div_data['name'],
                'contestants': div_data['contestants']
            }
        
        # Calculate category rankings per division
        if selected_round:
            round_categories = RoundCategory.query.filter_by(round_id=round_id).join(Category).order_by(Category.order).all()
            
            for rc in round_categories:
                category_division_rankings[rc.category.id] = {
                    'category': rc.category,
                    'divisions': {}
                }
                
                # Group by division for this category
                for div_id, div_data in division_data.items():
                    division_scores = []
                    
                    for participation in div_data['contestants']:
                        # Get scores for this category from this contestant
                        contestant_scores = Score.query.filter_by(
                            contestant_id=participation.contestant_id,
                            round_category_id=rc.id,
                            is_submitted=True
                        ).all()
                        
                        if contestant_scores:
                            avg_score = sum(s.raw_score for s in contestant_scores) / len(contestant_scores)
                            division_scores.append({
                                'participation': participation,
                                'score': avg_score
                            })
                    
                    # Sort scores within each division for this category
                    division_scores.sort(key=lambda x: x['score'], reverse=True)
                    
                    # Assign category rank within division
                    for idx, score_data in enumerate(division_scores):
                        score_data['category_rank'] = idx + 1
                    
                    if division_scores:
                        category_division_rankings[rc.category.id]['divisions'][div_id] = {
                            'name': div_data['name'],
                            'scores': division_scores
                        }
    
    return render_template('admin/results.html', 
                         rounds=rounds, 
                         divisions=divisions,
                         results=results,
                         overall_winners=overall_winners,
                         division_rankings=division_rankings,
                         category_division_rankings=category_division_rankings,
                         selected_round_id=round_id,
                         selected_division_id=division_id)

@admin_bp.route('/results/export/pdf')
@login_required
@admin_required
def export_results_pdf():
    round_id = request.args.get('round_id', type=int)
    division_id = request.args.get('division_id', type=int)
    
    if not round_id:
        flash('Please select a round to export.', 'error')
        return redirect(url_for('admin.results'))
    
    pdf_content = export_to_pdf(round_id, division_id)
    
    response = make_response(pdf_content)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=results_round_{round_id}.pdf'
    
    return response

@admin_bp.route('/results/export/csv')
@login_required
@admin_required
def export_results_csv():
    round_id = request.args.get('round_id', type=int)
    division_id = request.args.get('division_id', type=int)
    
    if not round_id:
        flash('Please select a round to export.', 'error')
        return redirect(url_for('admin.results'))
    
    csv_content = export_to_csv(round_id, division_id)
    
    response = make_response(csv_content)
    response.headers['Content-Type'] = 'text/csv'
    response.headers['Content-Disposition'] = f'attachment; filename=results_round_{round_id}.csv'
    
    return response

# Judge Management Routes
@admin_bp.route('/judges/<int:judge_id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_judge(judge_id):
    judge = User.query.get_or_404(judge_id)
    if judge.role != 'judge':
        flash('Invalid judge ID.', 'error')
        return redirect(url_for('admin.judges'))
    
    judge.is_active = not judge.is_active
    db.session.commit()
    
    status = 'activated' if judge.is_active else 'deactivated'
    flash(f'Judge "{judge.username}" has been {status}.', 'success')
    return redirect(url_for('admin.judges'))

@admin_bp.route('/judges/<int:judge_id>/reset_password', methods=['POST'])
@login_required
@admin_required
def reset_judge_password(judge_id):
    judge = User.query.get_or_404(judge_id)
    if judge.role != 'judge':
        flash('Invalid judge ID.', 'error')
        return redirect(url_for('admin.judges'))
    
    new_password = request.form.get('new_password')
    if not new_password:
        flash('New password is required.', 'error')
        return redirect(url_for('admin.judges'))
    
    judge.password_hash = generate_password_hash(new_password)
    db.session.commit()
    
    flash(f'Password reset for judge "{judge.username}".', 'success')
    return redirect(url_for('admin.judges'))

@admin_bp.route('/judges/<int:judge_id>/edit', methods=['POST'])
@login_required
@admin_required
def edit_judge(judge_id):
    judge = User.query.get_or_404(judge_id)
    if judge.role != 'judge':
        flash('Invalid judge ID.', 'error')
        return redirect(url_for('admin.judges'))
    
    first_name = request.form.get('first_name', '')
    last_name = request.form.get('last_name', '')
    email = request.form.get('email')
    
    if not email:
        flash('Email is required.', 'error')
        return redirect(url_for('admin.judges'))
    
    # Check if email is already taken by another user
    existing_user = User.query.filter_by(email=email).first()
    if existing_user and existing_user.id != judge.id:
        flash('Email already exists.', 'error')
        return redirect(url_for('admin.judges'))
    
    judge.email = email
    
    # Update or create judge profile
    if judge.judge_profile:
        judge.judge_profile.first_name = first_name
        judge.judge_profile.last_name = last_name
    else:
        judge_profile = Judge(
            user_id=judge.id,
            first_name=first_name,
            last_name=last_name
        )
        db.session.add(judge_profile)
    
    db.session.commit()
    flash(f'Judge "{judge.username}" updated successfully.', 'success')
    return redirect(url_for('admin.judges'))

# Category Management Routes
@admin_bp.route('/categories/<int:category_id>/edit', methods=['POST'])
@login_required
@admin_required
def edit_category(category_id):
    category = Category.query.get_or_404(category_id)
    
    name = request.form.get('name')
    description = request.form.get('description', '')
    weight = request.form.get('weight', 1.0, type=float)
    criteria = request.form.get('criteria', '')
    
    if not name:
        flash('Category name is required.', 'error')
        return redirect(url_for('admin.categories'))
    
    category.name = name
    category.description = description
    category.weight = weight / 100.0  # Convert percentage to decimal
    category.criteria = criteria
    
    db.session.commit()
    flash(f'Category "{name}" updated successfully.', 'success')
    return redirect(url_for('admin.categories'))

@admin_bp.route('/categories/<int:category_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_category(category_id):
    category = Category.query.get_or_404(category_id)
    
    # Check if category is being used in any rounds
    round_categories = RoundCategory.query.filter_by(category_id=category_id).first()
    if round_categories:
        flash('Cannot delete category that is being used in rounds.', 'error')
        return redirect(url_for('admin.categories'))
    
    category.is_active = False
    db.session.commit()
    flash(f'Category "{category.name}" deleted successfully.', 'success')
    return redirect(url_for('admin.categories'))

@admin_bp.route('/categories/<int:category_id>/move_up', methods=['POST'])
@login_required
@admin_required
def move_category_up(category_id):
    category = Category.query.get_or_404(category_id)
    
    # Find the category with the next lower order
    prev_category = Category.query.filter(
        Category.order < category.order,
        Category.is_active == True
    ).order_by(Category.order.desc()).first()
    
    if prev_category:
        # Swap orders
        category.order, prev_category.order = prev_category.order, category.order
        db.session.commit()
        flash(f'Category "{category.name}" moved up.', 'success')
    else:
        flash('Category is already at the top.', 'info')
    
    return redirect(url_for('admin.categories'))

@admin_bp.route('/categories/<int:category_id>/move_down', methods=['POST'])
@login_required
@admin_required
def move_category_down(category_id):
    category = Category.query.get_or_404(category_id)
    
    # Find the category with the next higher order
    next_category = Category.query.filter(
        Category.order > category.order,
        Category.is_active == True
    ).order_by(Category.order.asc()).first()
    
    if next_category:
        # Swap orders
        category.order, next_category.order = next_category.order, category.order
        db.session.commit()
        flash(f'Category "{category.name}" moved down.', 'success')
    else:
        flash('Category is already at the bottom.', 'info')
    
    return redirect(url_for('admin.categories'))

# Contestant Management Routes
@admin_bp.route('/contestants/<int:contestant_id>/edit', methods=['POST'])
@login_required
@admin_required
def edit_contestant(contestant_id):
    contestant = Contestant.query.get_or_404(contestant_id)
    
    name = request.form.get('name')
    photo_url = request.form.get('photo_url', '')
    
    if not name:
        flash('Contestant name is required.', 'error')
        return redirect(url_for('admin.contestants'))
    
    contestant.name = name
    contestant.photo_url = photo_url if photo_url else None
    
    db.session.commit()
    flash(f'Contestant "{name}" updated successfully.', 'success')
    return redirect(url_for('admin.contestants'))

@admin_bp.route('/contestants/<int:contestant_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_contestant(contestant_id):
    contestant = Contestant.query.get_or_404(contestant_id)
    
    # Check if contestant has scores
    has_scores = Score.query.filter_by(contestant_id=contestant_id).first()
    if has_scores:
        flash('Cannot delete contestant who has submitted scores. Deactivate instead.', 'error')
        return redirect(url_for('admin.contestants'))
    
    contestant.is_active = False
    db.session.commit()
    flash(f'Contestant "{contestant.name}" deleted successfully.', 'success')
    return redirect(url_for('admin.contestants'))
