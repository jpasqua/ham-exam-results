"""Notice for the retired PythonAnywhere site."""

from flask import Flask, render_template, request
from urllib.parse import urlencode

app = Flask(__name__)
NEW_SITE = "https://kr4ml.net/ham_exam_results/"


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def notice(path):
    # Preserve branding links, but never forward arbitrary query parameters.
    team = request.args.get('team')
    brand = request.args.get('brand')
    params = {'team': team} if team else {'brand': brand} if brand else {}
    destination = NEW_SITE + ('?' + urlencode(params) if params else '')
    return render_template('notice.html', destination=destination)


if __name__ == '__main__':
    app.run()
