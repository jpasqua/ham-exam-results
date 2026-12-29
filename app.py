import os
import importlib.util
import tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import stats_store
from flask import Flask, request, render_template
import processor  # local module for PDF parsing and reporting
from config import BRANDING_PROFILES, DEFAULT_TEAM

# A broken or missing component must not stop the public app from starting.
try:
    component_dir = os.environ.get('DASHBOARD_AUTH_DIR')
    if component_dir:
        spec = importlib.util.spec_from_file_location(
            'dashboard_auth_v1', Path(component_dir) / '__init__.py')
        dashboard_auth = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dashboard_auth)
    else:
        import dashboard_auth_v1 as dashboard_auth
except Exception:
    dashboard_auth = None

# Initialize the Flask app
app = Flask(__name__)

# Configuration: where to save uploads and max file size (16 MB)
app.config['UPLOAD_FOLDER'] = '/tmp'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

def selected_team():
    selected = (
        request.args.get('team')
        or request.args.get('brand')
        or DEFAULT_TEAM
    ).upper()
    return selected if selected in BRANDING_PROFILES else DEFAULT_TEAM

@app.context_processor
def inject_branding():
    return dict(branding=BRANDING_PROFILES[selected_team()])

def stats_directory():
    return Path(os.environ.get("HAM_RESULTS_STATS_DIR", str(Path(app.root_path) / "stats")))

def exam_type_from_designator(designator):
    """
    Given a question designator like 'T6B02', return the exam type.

    Args:
        designator (str): Question designator (first letter T/G/E)

    Returns:
        str: 'Technician', 'General', 'Amateur Extra', or 'Unknown'
    """
    exam_map = {'T': 'Technician', 'G': 'General', 'E': 'Amateur Extra'}
    return exam_map.get(designator[0].upper(), 'Unknown')

@app.route('/', methods=['GET', 'POST'])
def index():
    """
    Main route to handle file upload and results display.

    - GET: Render the upload page.
    - POST: Handle uploaded PDF, parse results, and display report.
    """
    if request.method == 'GET' and request.args.get('view') == 'stats':
        if dashboard_auth is None:
            app.logger.error('Dashboard authentication component unavailable')
            return 'Dashboard authentication is unavailable.', 503, {'Cache-Control': 'no-store'}
        # A missing override uses the shared home-directory file. An explicitly
        # configured path is never replaced by the default if it is invalid.
        password_file = os.environ.get('DASHBOARD_PASSWORD_FILE')
        if password_file is None:
            password_file = str(Path.home() / '.dashboard_password')
        denial = dashboard_auth.check(request.environ, password_file)
        if denial is not None:
            status, headers, body = denial
            if status.startswith('503'):
                app.logger.error('Dashboard authentication configuration unavailable')
            return body, int(status[:3]), dict(headers)
        period = request.args.get('period', 'all')
        if period not in ('all', '30'):
            return 'Invalid statistics period.', 400, {'Cache-Control': 'no-store'}
        try:
            counts, exam_counts = stats_store.snapshot(stats_directory())
        except (OSError, ValueError):
            app.logger.exception('Unable to read report statistics')
            return 'Statistics are currently unavailable.', 503, {'Cache-Control': 'no-store'}
        cutoff = (datetime.now(timezone.utc).date() - timedelta(days=29)).isoformat()
        days, teams = Counter(), Counter()
        for (day, team), count in counts.items():
            if period == 'all' or day >= cutoff:
                days[day] += count
                teams[team] += count
        exam_totals = Counter()
        for (day, team, exam_class, outcome), count in exam_counts.items():
            if period == 'all' or day >= cutoff:
                exam_totals[(team, exam_class, outcome)] += count
        exam_rows = [(team, exam_class,
                      exam_totals[(team, exam_class, 'Passed')],
                      exam_totals[(team, exam_class, 'Failed')])
                     for team in sorted({key[0] for key in exam_totals})
                     for exam_class in stats_store.CLASSES
                     if exam_totals[(team, exam_class, 'Passed')] or exam_totals[(team, exam_class, 'Failed')]]
        response = app.make_response(render_template(
            'stats.html', period=period, days=sorted(days.items(), reverse=True),
            teams=sorted(teams.items(), key=lambda item: (-item[1], item[0])),
            total=sum(days.values()), exam_rows=exam_rows))
        response.headers['X-Robots-Tag'] = 'noindex, nofollow'
        response.headers['Cache-Control'] = 'no-store'
        return response

    if request.method == 'POST':
        file = request.files.get('pdf_file')
        if not file or file.filename == '':
            # No file provided
            return render_template('upload.html', error='Please select a file')

        if not file.filename.lower().endswith('.pdf'):
            # Invalid file type
            return render_template('upload.html', error='Only PDF files are allowed')

        # Save the uploaded file to a temp location
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(dir=app.config['UPLOAD_FOLDER'], suffix='.pdf', delete=False) as temp_file:
                temp_path = temp_file.name
                file.save(temp_file)
            # Parse the PDF to extract all results
            applicant_name, results = processor.parse_exam_pdf(temp_path)

            if not applicant_name or not results:
                print(
                    "[WARN] PDF parsed but no applicant name or exam results were extracted. "
                    f"results_count={len(results) if results else 0}"
                )
                return render_template(
                    'upload.html',
                    error="We could not extract any results from this file. "
                          "Please make sure you are uploading an ExamTools 'Results' PDF."
                )

            response = render_template(
                'report.html',
                applicant=applicant_name,
                results=results
            )
            try:
                exams = [(exam.get('exam_type'), (exam.get('score') or {}).get('status'))
                         for exam in results]
                stats_store.append(stats_directory(), selected_team(), exams)
            except (OSError, ValueError):
                app.logger.exception('Unable to record report statistics')
            return response

        except FileNotFoundError as e:
            print(f"[ERROR] Missing question pool file: {e}")
            return render_template(
                'upload.html',
                error="This exam uses a question pool that is not installed on this server yet. "
                      "Please contact the site administrator to add the matching pool file."
            )

        except Exception as e:
            # Log error and show friendly message
            print(f"[ERROR] Failed to process PDF: {e}")
            return render_template(
                'upload.html',
                error="We were not able to read the results. Please ensure that you have uploaded "
                      "a valid 'Results' PDF from ExamTools."
            )

        finally:
            # Ensure the uploaded temp file is always deleted
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)

    # GET request: just render the upload page
    return render_template('upload.html')
