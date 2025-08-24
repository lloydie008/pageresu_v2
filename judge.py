from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from functools import wraps
from app import db
from models import User, Division, Contestant, Category, Round, RoundCategory, RoundParticipation, Score
import json
from datetime import datetime

judge_bp = Blueprint('judge', __name__)

def judge_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@judge_bp.route('/dashboard')
@login_required
@judge_required
def dashboard():
    # Get active rounds with categories that this judge can score
    active_round_categories = db.session.query(RoundCategory).join(Round).filter(
        Round.is_active == True,
        Round.is_locked == False,
        RoundCategory.is_active == True,
        RoundCategory.is_locked == False
    ).all()
    
    # Get judge's scoring progress
    judge_scores = Score.query.filter_by(judge_id=current_user.id).all()
    
    return render_template('judge/dashboard.html', 
                         active_round_categories=active_round_categories,
                         judge_scores=judge_scores)

@judge_bp.route('/score/by-category/<int:round_category_id>')
@login_required
@judge_required
def score_by_category(round_category_id):
    round_category = RoundCategory.query.get_or_404(round_category_id)
    
    # Check if this round/category is available for scoring
    if not round_category.round.is_active or round_category.round.is_locked or round_category.is_locked:
        flash('This category is not available for scoring.', 'error')
        return redirect(url_for('judge.dashboard'))
    
    # Get contestants participating in this round
    contestants = db.session.query(Contestant).join(
        RoundParticipation
    ).filter(RoundParticipation.round_id == round_category.round_id).order_by(
        Contestant.division_id, Contestant.number
    ).all()
    
    # Get existing scores for this judge
    existing_scores = {}
    scores = Score.query.filter_by(
        judge_id=current_user.id,
        round_category_id=round_category_id
    ).all()
    
    for score in scores:
        existing_scores[score.contestant_id] = score
    
    return render_template('judge/score_by_category.html',
                         round_category=round_category,
                         contestants=contestants,
                         existing_scores=existing_scores)

@judge_bp.route('/score/by-contestant/<int:contestant_id>')
@login_required
@judge_required
def score_by_contestant(contestant_id):
    contestant = Contestant.query.get_or_404(contestant_id)
    
    # Get active round categories for rounds this contestant is participating in
    round_categories = db.session.query(RoundCategory).join(Round).join(
        RoundParticipation, RoundCategory.round_id == RoundParticipation.round_id
    ).filter(
        Round.is_active == True,
        Round.is_locked == False,
        RoundCategory.is_active == True,
        RoundCategory.is_locked == False,
        RoundParticipation.contestant_id == contestant_id
    ).all()
    
    # Get existing scores for this judge and contestant
    existing_scores = {}
    scores = Score.query.filter_by(
        judge_id=current_user.id,
        contestant_id=contestant_id
    ).all()
    
    for score in scores:
        existing_scores[score.round_category_id] = score
    
    return render_template('judge/score_by_contestant.html',
                         contestant=contestant,
                         round_categories=round_categories,
                         existing_scores=existing_scores)

@judge_bp.route('/score/submit', methods=['POST'])
@login_required
@judge_required
def submit_score():
    contestant_id = request.form.get('contestant_id', type=int)
    round_category_id = request.form.get('round_category_id', type=int)
    raw_score = request.form.get('raw_score', type=float)
    criteria_scores = request.form.get('criteria_scores', '{}')
    
    if not all([contestant_id, round_category_id, raw_score is not None]):
        flash('Missing required score data.', 'error')
        return redirect(url_for('judge.dashboard'))
    
    # Validate score range
    if raw_score < 0 or raw_score > 100:
        flash('Score must be between 0 and 100.', 'error')
        return redirect(request.referrer or url_for('judge.dashboard'))
    
    # Check if round/category is still available for scoring
    round_category = RoundCategory.query.get_or_404(round_category_id)
    if not round_category.round.is_active or round_category.round.is_locked or round_category.is_locked:
        flash('This category is no longer available for scoring.', 'error')
        return redirect(url_for('judge.dashboard'))
    
    # Calculate weighted score
    weighted_score = raw_score * round_category.category.weight
    
    # Check if score already exists
    existing_score = Score.query.filter_by(
        judge_id=current_user.id,
        contestant_id=contestant_id,
        round_category_id=round_category_id
    ).first()
    
    if existing_score:
        # Update existing score
        existing_score.raw_score = raw_score
        existing_score.weighted_score = weighted_score
        existing_score.criteria_scores = criteria_scores
        existing_score.is_submitted = True
        existing_score.submitted_at = datetime.utcnow()
        existing_score.updated_at = datetime.utcnow()
    else:
        # Create new score
        score = Score(
            judge_id=current_user.id,
            contestant_id=contestant_id,
            category_id=round_category.category_id,
            round_category_id=round_category_id,
            raw_score=raw_score,
            weighted_score=weighted_score,
            criteria_scores=criteria_scores,
            is_submitted=True,
            submitted_at=datetime.utcnow()
        )
        db.session.add(score)
    
    db.session.commit()
    
    flash('Score submitted successfully.', 'success')
    return redirect(request.referrer or url_for('judge.dashboard'))

@judge_bp.route('/scores/bulk-submit', methods=['POST'])
@login_required
@judge_required
def bulk_submit_scores():
    """Submit multiple scores at once (for category view)"""
    round_category_id = request.form.get('round_category_id', type=int)
    
    if not round_category_id:
        flash('Invalid round category.', 'error')
        return redirect(url_for('judge.dashboard'))
    
    # Check if round/category is still available for scoring
    round_category = RoundCategory.query.get_or_404(round_category_id)
    if not round_category.round.is_active or round_category.round.is_locked or round_category.is_locked:
        flash('This category is no longer available for scoring.', 'error')
        return redirect(url_for('judge.dashboard'))
    
    scores_submitted = 0
    
    # Process each score
    for key, value in request.form.items():
        if key.startswith('score_'):
            try:
                contestant_id = int(key.split('_')[1])
                raw_score = float(value)
                
                if raw_score < 0 or raw_score > 100:
                    continue
                
                # Calculate weighted score
                weighted_score = raw_score * round_category.category.weight
                
                # Check if score already exists
                existing_score = Score.query.filter_by(
                    judge_id=current_user.id,
                    contestant_id=contestant_id,
                    round_category_id=round_category_id
                ).first()
                
                if existing_score:
                    existing_score.raw_score = raw_score
                    existing_score.weighted_score = weighted_score
                    existing_score.is_submitted = True
                    existing_score.submitted_at = datetime.utcnow()
                    existing_score.updated_at = datetime.utcnow()
                else:
                    score = Score(
                        judge_id=current_user.id,
                        contestant_id=contestant_id,
                        category_id=round_category.category_id,
                        round_category_id=round_category_id,
                        raw_score=raw_score,
                        weighted_score=weighted_score,
                        is_submitted=True,
                        submitted_at=datetime.utcnow()
                    )
                    db.session.add(score)
                
                scores_submitted += 1
                
            except (ValueError, IndexError):
                continue
    
    db.session.commit()
    
    flash(f'{scores_submitted} scores submitted successfully.', 'success')
    return redirect(url_for('judge.score_by_category', round_category_id=round_category_id))

@judge_bp.route('/scores/bulk-submit-all', methods=['POST'])
@login_required
@judge_required
def bulk_submit_all_scores():
    """Submit all scores at once (for contestant view with all categories)"""
    scores_submitted = 0
    
    # Process each score in format: score_<contestant_id>_<round_category_id>
    for key, value in request.form.items():
        if key.startswith('score_') and '_' in key[6:]:  # Skip 'score_' prefix
            try:
                parts = key.split('_')
                if len(parts) != 3:
                    continue
                    
                contestant_id = int(parts[1])
                round_category_id = int(parts[2])
                raw_score = float(value)
                
                if raw_score < 0 or raw_score > 100:
                    continue
                
                # Get round category to check availability and get weight
                round_category = RoundCategory.query.get(round_category_id)
                if not round_category or not round_category.round.is_active or round_category.round.is_locked or round_category.is_locked:
                    continue
                
                # Calculate weighted score
                weighted_score = raw_score * round_category.category.weight
                
                # Check if score already exists
                existing_score = Score.query.filter_by(
                    judge_id=current_user.id,
                    contestant_id=contestant_id,
                    round_category_id=round_category_id
                ).first()
                
                if existing_score:
                    existing_score.raw_score = raw_score
                    existing_score.weighted_score = weighted_score
                    existing_score.is_submitted = True
                    existing_score.submitted_at = datetime.utcnow()
                    existing_score.updated_at = datetime.utcnow()
                else:
                    score = Score(
                        judge_id=current_user.id,
                        contestant_id=contestant_id,
                        category_id=round_category.category_id,
                        round_category_id=round_category_id,
                        raw_score=raw_score,
                        weighted_score=weighted_score,
                        is_submitted=True,
                        submitted_at=datetime.utcnow()
                    )
                    db.session.add(score)
                
                scores_submitted += 1
                
            except (ValueError, IndexError):
                continue
    
    db.session.commit()
    
    flash(f'{scores_submitted} scores submitted successfully.', 'success')
    return redirect(url_for('judge.dashboard'))
