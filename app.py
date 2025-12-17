from flask import Flask, render_template, request, redirect, url_for, flash
from rdflib import Graph, Namespace, RDF, Literal, XSD, URIRef
import os, decimal, uuid

ONTOLOGY_PATH = os.environ.get("ONTOLOGY_PATH", "algebra_its_nishanth.owl")
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "dev-secret")

EX = Namespace("http://nishanth.org/algebra-its-nishanth#")

def load_graph():
    g = Graph()
    g.parse(ONTOLOGY_PATH, format="xml")
    g.bind("ex", EX)
    return g

def save_graph(g):
    g.serialize(destination=ONTOLOGY_PATH, format="xml")

def list_exercises():

    g = load_graph()
    q = """
    PREFIX ex: <http://nishanth.org/algebra-its-nishanth#>
    SELECT DISTINCT ?e ?text WHERE {
      ?e a ex:Exercise .
      OPTIONAL { ?e ex:hasText ?text . }
      # Exclude resources that are also typed as Attempt to avoid confusion
      FILTER NOT EXISTS { ?e a ex:Attempt . }
    } ORDER BY ?e
    """
    res = []
    for row in g.query(q):
        uri = str(row.e)
        text = str(row.text) if row.text else ""
        res.append({"uri": uri, "id": uri.split('#')[-1], "text": text})
    return res



def fetch_solution(ex_uri):
    g = load_graph()
    for sol in g.objects(URIRef(ex_uri), EX.hasSolution):
        val = None; expl = None
        for v in g.objects(sol, EX.expectedValue):
            try:
                val = float(str(v))
            except:
                val = None
            break
        for e in g.objects(sol, EX.explanation):
            expl = str(e); break
        return sol, val, expl
    return None, None, None

def parse_numeric(text):
    t = text.strip()
    try:
        if '/' in t:
            n,d = t.split('/')
            return float(decimal.Decimal(n) / decimal.Decimal(d))
        return float(t)
    except:
        try:
            t2 = t.replace(' ', '')
            if '/' in t2:
                n,d = t2.split('/')
                return float(decimal.Decimal(n) / decimal.Decimal(d))
            return float(t2)
        except:
            return None

@app.route('/')
def index():
    exs = list_exercises()
    return render_template('index.html', exercises=exs)

@app.route('/exercise/<eid>')
def exercise(eid):
    exs = list_exercises()
    ex = next((e for e in exs if e['id']==eid), None)
    if not ex:
        flash("Exercise not found", "danger")
        return redirect(url_for('index'))
    return render_template('exercise.html', exercise=ex)

@app.route('/submit/<eid>', methods=['POST'])
def submit(eid):
    ans = request.form.get('answer_text','').strip()
    used_val = parse_numeric(ans)
    g = load_graph()
    ex_uri = str(EX[eid]) if not eid.startswith('exercise_') else str(EX[eid])
    # create Attempt
    attempt = EX['attempt_'+uuid.uuid4().hex[:8]]
    g.add((attempt, RDF.type, EX.Attempt))
    g.add((attempt, EX.performedBy, EX.learner_nishanth))
    g.add((attempt, EX.attemptedExercise, URIRef(ex_uri)))
    g.add((attempt, EX.hasText, Literal(ans)))
    if used_val is not None:
        g.add((attempt, EX.usedValue, Literal(str(used_val), datatype=XSD.decimal)))
    # evaluate
    sol_ref, expected, explanation = fetch_solution(ex_uri)
    feedback = []
    if expected is None:
        feedback.append("No solution found for this exercise in ontology.")
    else:
        if used_val is None:
            feedback.append("Could not parse numeric answer. Enter like 4, -0.5 or 3/4.")
            feedback.append("Solution: " + str(expected))
            if explanation: feedback.append("Why: "+explanation)
        else:
            if abs(used_val - expected) < 1e-6:
                # correct
                # find a hint_correct text
                for h in g.subjects(RDF.type, EX.Hint):
                    for t in g.objects(h, EX.hasText):
                        if "Good work" in str(t) or "Good job" in str(t):
                            feedback.append(str(t)); g.add((attempt, EX.hasFeedback, h)); break
                    if feedback: break
                if not feedback:
                    feedback.append("Correct. " + (explanation or ""))
                feedback.append("Solution: " + str(expected))
            else:
                # incorrect
                err = None
                for e in g.objects(URIRef(ex_uri), EX.producesError):
                    err = e; break
                if err:
                    g.add((attempt, EX.producesError, err))
                    for h in g.objects(err, EX.suggestsHint):
                        g.add((attempt, EX.hasFeedback, h))
                        for t in g.objects(h, EX.hasText):
                            feedback.append(str(t))
                # sign heuristic
                if abs(used_val + expected) < 1e-6:
                    for t in g.objects(EX.hint_sign_mistake, EX.hasText):
                        feedback.append(str(t))
                feedback.append("Solution: " + str(expected))
                if explanation: feedback.append("Why: " + explanation)
    save_graph(g)
    return render_template('result.html', hints=feedback, answer=ans, expected=expected)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=7000, debug=True)
