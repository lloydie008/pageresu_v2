from app import db
from models import Round, RoundParticipation, Score, Contestant, Category, Division, RoundCategory
from sqlalchemy import func
import csv
import io
from datetime import datetime

def calculate_round_results(round_id):
    """Calculate total scores and rankings for a round"""
    round_obj = Round.query.get(round_id)
    if not round_obj:
        return False
    
    # Get all contestants participating in this round
    participations = RoundParticipation.query.filter_by(round_id=round_id).all()
    
    for participation in participations:
        # Calculate total weighted score for this contestant across all categories
        total_score = db.session.query(func.sum(Score.weighted_score)).filter_by(
            contestant_id=participation.contestant_id
        ).join(Score.round_category).filter_by(round_id=round_id).scalar() or 0.0
        
        participation.total_score = total_score
    
    db.session.commit()
    
    # Calculate rankings within each division
    divisions = Division.query.filter_by(is_active=True).all()
    
    for division in divisions:
        # Get participations for this division, ordered by total score
        division_participations = db.session.query(RoundParticipation).join(Contestant).filter(
            RoundParticipation.round_id == round_id,
            Contestant.division_id == division.id
        ).order_by(RoundParticipation.total_score.desc()).all()
        
        # Assign rankings
        for rank, participation in enumerate(division_participations, 1):
            participation.rank = rank
    
    db.session.commit()
    return True

def advance_contestants(round_id, top_n):
    """Advance top N contestants from each division to the next round"""
    current_round = Round.query.get(round_id)
    if not current_round:
        return False
    
    # Find or create next round
    next_round = Round.query.filter_by(round_number=current_round.round_number + 1).first()
    if not next_round:
        return False
    
    divisions = Division.query.filter_by(is_active=True).all()
    
    for division in divisions:
        # Get top N contestants from this division
        top_contestants = db.session.query(RoundParticipation).join(Contestant).filter(
            RoundParticipation.round_id == round_id,
            Contestant.division_id == division.id,
            RoundParticipation.rank <= top_n
        ).all()
        
        # Add them to next round
        for participation in top_contestants:
            # Check if already in next round
            existing = RoundParticipation.query.filter_by(
                round_id=next_round.id,
                contestant_id=participation.contestant_id
            ).first()
            
            if not existing:
                next_participation = RoundParticipation(
                    round_id=next_round.id,
                    contestant_id=participation.contestant_id,
                    advanced_from_previous=True
                )
                db.session.add(next_participation)
    
    db.session.commit()
    return True

def export_to_csv(round_id, division_id=None):
    """Export round results to CSV format"""
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Get round info
    round_obj = Round.query.get(round_id)
    if not round_obj:
        return ""
    
    # Write header
    writer.writerow([f"Results for {round_obj.name}"])
    writer.writerow([f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
    writer.writerow([])
    
    # Get results
    query = db.session.query(RoundParticipation).join(Contestant).filter(
        RoundParticipation.round_id == round_id
    )
    
    if division_id:
        query = query.filter(Contestant.division_id == division_id)
    
    results = query.order_by(Contestant.division_id, RoundParticipation.rank).all()
    
    if results:
        # Write column headers
        writer.writerow(['Rank', 'Contestant Number', 'Contestant Name', 'Division', 'Total Score'])
        
        # Write data
        for result in results:
            division_name = result.contestant.division.name
            contestant_number = f"{division_name} #{result.contestant.number}"
            
            writer.writerow([
                result.rank,
                contestant_number,
                result.contestant.name,
                division_name,
                f"{result.total_score:.2f}"
            ])
    
    return output.getvalue()

def export_to_pdf(round_id, division_id=None):
    """Export round results to PDF format using WeasyPrint"""
    try:
        from weasyprint import HTML, CSS
        from weasyprint.text.fonts import FontConfiguration
    except ImportError:
        # Fallback if WeasyPrint is not available
        return export_to_csv(round_id, division_id).encode('utf-8')
    
    # Get round info
    round_obj = Round.query.get(round_id)
    if not round_obj:
        return b""
    
    if division_id:
        division_name = Division.query.get(division_id).name
        title = f"Results for {round_obj.name} - {division_name} Division"
    else:
        title = f"Results for {round_obj.name}"
    
    # Get all participations for ranking calculations
    all_participations = RoundParticipation.query.filter_by(round_id=round_id).join(Contestant).all()
    
    # Group by division and calculate division rankings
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
    
    # Sort contestants within each division by total score
    for div_id, div_data in division_data.items():
        div_data['contestants'].sort(key=lambda x: x.total_score or 0, reverse=True)
        for idx, contestant in enumerate(div_data['contestants']):
            contestant.division_rank = idx + 1
    
    # Get category rankings
    round_categories = RoundCategory.query.filter_by(round_id=round_id).join(Category).order_by(Category.order).all()
    category_rankings = {}
    
    for rc in round_categories:
        category_rankings[rc.category.id] = {
            'category': rc.category,
            'divisions': {}
        }
        
        for div_id, div_data in division_data.items():
            division_scores = []
            
            for participation in div_data['contestants']:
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
            
            division_scores.sort(key=lambda x: x['score'], reverse=True)
            for idx, score_data in enumerate(division_scores):
                score_data['category_rank'] = idx + 1
            
            if division_scores:
                category_rankings[rc.category.id]['divisions'][div_id] = {
                    'name': div_data['name'],
                    'scores': division_scores
                }
    
    # Filter results if specific division requested
    if division_id:
        filtered_data = {division_id: division_data[division_id]} if division_id in division_data else {}
        division_data = filtered_data
    
    # Generate HTML
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>{title}</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 20px; font-size: 12px; }}
            .header {{ text-align: center; margin-bottom: 30px; border-bottom: 2px solid #333; padding-bottom: 15px; }}
            .header h1 {{ color: #333; margin-bottom: 10px; font-size: 24px; }}
            .header p {{ color: #666; margin: 5px 0; }}
            .section {{ margin-bottom: 40px; page-break-inside: avoid; }}
            .section h2 {{ color: #333; font-size: 18px; margin-bottom: 15px; border-bottom: 1px solid #ddd; padding-bottom: 5px; }}
            .section h3 {{ color: #666; font-size: 14px; margin-bottom: 10px; }}
            table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
            th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
            th {{ background-color: #f5f5f5; font-weight: bold; font-size: 11px; }}
            tr:nth-child(even) {{ background-color: #f9f9f9; }}
            .rank-1 {{ background-color: #ffd700 !important; color: #000 !important; font-weight: bold; }}
            .rank-2 {{ background-color: #c0c0c0 !important; color: #000 !important; font-weight: bold; }}
            .rank-3 {{ background-color: #cd7f32 !important; color: #fff !important; font-weight: bold; }}
            .division-name {{ font-weight: bold; color: #333; }}
            @page {{ size: A4; margin: 1cm; }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>{title}</h1>
            <p>Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
    """
    
    # Overall Rankings per Division
    html_content += """
        <div class="section">
            <h2>Overall Rankings Per Division</h2>
    """
    
    for div_id, div_data in division_data.items():
        html_content += f"""
            <h3 class="division-name">{div_data['name']} Division</h3>
            <table>
                <thead>
                    <tr>
                        <th>Division Rank</th>
                        <th>Contestant</th>
                        <th>Name</th>
                        <th>Total Score</th>
                    </tr>
                </thead>
                <tbody>
        """
        
        for contestant in div_data['contestants']:
            rank_class = ""
            if contestant.division_rank == 1:
                rank_class = "rank-1"
            elif contestant.division_rank == 2:
                rank_class = "rank-2"
            elif contestant.division_rank == 3:
                rank_class = "rank-3"
            
            html_content += f"""
                <tr class="{rank_class}">
                    <td>{contestant.division_rank}</td>
                    <td>{div_data['name']} #{contestant.contestant.number}</td>
                    <td>{contestant.contestant.name}</td>
                    <td>{contestant.total_score:.2f}</td>
                </tr>
            """
        
        html_content += """
                </tbody>
            </table>
        """
    
    html_content += "</div>"
    
    # Category Rankings per Division
    html_content += """
        <div class="section">
            <h2>Category Rankings Per Division</h2>
    """
    
    for cat_id, cat_data in category_rankings.items():
        if not cat_data['divisions']:
            continue
            
        html_content += f"""
            <h3>{cat_data['category'].name} Category</h3>
        """
        
        for div_id, div_data in cat_data['divisions'].items():
            if division_id and div_id != division_id:
                continue
                
            html_content += f"""
                <h4 class="division-name">{div_data['name']} Division</h4>
                <table>
                    <thead>
                        <tr>
                            <th>Category Rank</th>
                            <th>Contestant</th>
                            <th>Name</th>
                            <th>Category Score</th>
                        </tr>
                    </thead>
                    <tbody>
            """
            
            for score_data in div_data['scores']:
                rank_class = ""
                if score_data['category_rank'] == 1:
                    rank_class = "rank-1"
                elif score_data['category_rank'] == 2:
                    rank_class = "rank-2"
                elif score_data['category_rank'] == 3:
                    rank_class = "rank-3"
                
                html_content += f"""
                    <tr class="{rank_class}">
                        <td>{score_data['category_rank']}</td>
                        <td>{div_data['name']} #{score_data['participation'].contestant.number}</td>
                        <td>{score_data['participation'].contestant.name}</td>
                        <td>{score_data['score']:.1f}</td>
                    </tr>
                """
            
            html_content += """
                    </tbody>
                </table>
            """
    
    html_content += """
        </div>
        
        <!-- Judge Signatures Section -->
        <div class="section signature-section" style="margin-top: 50px; page-break-inside: avoid;">
            <h2>Judge Signatures</h2>
            <p style="margin-bottom: 30px; color: #666;">This certifies that the results above are accurate and have been verified by the judging panel.</p>
            <div style="display: flex; flex-wrap: wrap; justify-content: space-between; margin-top: 40px;">
                <div style="width: 45%; margin-bottom: 40px;">
                    <div style="border-bottom: 2px solid #333; width: 250px; margin-bottom: 10px; height: 30px;"></div>
                    <p style="margin: 0; font-size: 12px; color: #666;">Judge Signature</p>
                    <p style="margin: 5px 0 0 0; font-size: 10px; color: #999;">Date: ________________</p>
                </div>
                <div style="width: 45%; margin-bottom: 40px;">
                    <div style="border-bottom: 2px solid #333; width: 250px; margin-bottom: 10px; height: 30px;"></div>
                    <p style="margin: 0; font-size: 12px; color: #666;">Judge Signature</p>
                    <p style="margin: 5px 0 0 0; font-size: 10px; color: #999;">Date: ________________</p>
                </div>
                <div style="width: 45%; margin-bottom: 40px;">
                    <div style="border-bottom: 2px solid #333; width: 250px; margin-bottom: 10px; height: 30px;"></div>
                    <p style="margin: 0; font-size: 12px; color: #666;">Judge Signature</p>
                    <p style="margin: 5px 0 0 0; font-size: 10px; color: #999;">Date: ________________</p>
                </div>
                <div style="width: 45%; margin-bottom: 40px;">
                    <div style="border-bottom: 2px solid #333; width: 250px; margin-bottom: 10px; height: 30px;"></div>
                    <p style="margin: 0; font-size: 12px; color: #666;">Judge Signature</p>
                    <p style="margin: 5px 0 0 0; font-size: 10px; color: #999;">Date: ________________</p>
                </div>
            </div>
            <div style="margin-top: 50px; text-align: center;">
                <div style="border-bottom: 2px solid #333; width: 300px; margin: 0 auto 10px auto; height: 30px;"></div>
                <p style="margin: 0; font-size: 12px; color: #666; font-weight: bold;">Chief Judge / Event Coordinator</p>
                <p style="margin: 5px 0 0 0; font-size: 10px; color: #999;">Date: ________________</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    # Generate PDF
    try:
        font_config = FontConfiguration()
        html = HTML(string=html_content)
        css = CSS(string="""
            @page { 
                size: A4; 
                margin: 1cm; 
            }
        """, font_config=font_config)
        
        pdf = html.write_pdf(stylesheets=[css], font_config=font_config)
        return pdf
    except Exception as e:
        # Fallback to CSV if PDF generation fails
        print(f"PDF generation failed: {e}")
        return export_to_csv(round_id, division_id).encode('utf-8')
