from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "secret"

events = [
    {"id": 1, "name": "Music Fest", "date": "2026-05-10", "venue": "Delhi", "category": "Music", "image": "music.jpg"},
    {"id": 2, "name": "Tech Conference", "date": "2026-05-15", "venue": "Noida", "category": "Tech", "image": "tech.jpg"},
    {"id": 3, "name": "Art Exhibition", "date": "2026-05-20", "venue": "Gurgaon", "category": "Art", "image": "art.jpg"},
]

@app.route('/')
def home():
    return render_template('index.html')
@app.route('/admin')
def admin():
    return render_template('admin.html', events=events)


@app.route('/admin/add', methods=['POST'])
def add_event():
    new_event = {
        "id": len(events) + 1,
        "name": request.form['name'],
        "date": request.form['date'],
        "venue": request.form['venue']
    }
    events.append(new_event)
    return redirect('/admin')


@app.route('/admin/delete/<int:id>')
def delete_event(id):
    global events
    events = [e for e in events if e["id"] != id]
    return redirect('/admin')

@app.route('/events')
def events_page():
    return render_template('events.html', events=events)

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        flash("Registration Successful!")
        return redirect('/events')
    return render_template('register.html')





if __name__ == "__main__":
    app.run(debug=True)