"""Flask web dashboard: a lookup form, a results table and a map."""

from flask import Flask, jsonify, render_template, request

from . import api


def create_app():
    app = Flask(__name__)

    @app.route("/", methods=["GET", "POST"])
    def index():
        records, notes, errors = [], [], []
        query = ""
        if request.method == "POST":
            query = request.form.get("ips", "")
            ips = [part for part in query.replace(",", " ").split() if part]
            if ips:
                records, errors = api.lookup_many(ips)
            else:
                errors.append("Enter at least one IP address.")
        else:
            try:
                records, notes = api.lookup_self()
            except api.GeoLookupError as exc:
                errors.append(str(exc))
        return render_template(
            "index.html",
            records=[r.to_dict() for r in records],
            notes=notes,
            errors=errors,
            query=query,
        )

    @app.route("/api/lookup/<ip>")
    def lookup_json(ip):
        """JSON endpoint so other tools can use the mapper as a REST API."""
        try:
            return jsonify(api.lookup(ip).to_dict())
        except api.GeoLookupError as exc:
            return jsonify({"error": True, "reason": str(exc)}), 400

    return app
