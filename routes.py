import os
from datetime import datetime
from flask import Blueprint, abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename, send_file
from models import AuditLog, Document, DocumentShare, User, db

main_bp = Blueprint("main", __name__)

UPLOAD_FOLDER = "private_storage"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


@main_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email")
        pwd = request.form.get("password")
        if User.query.filter_by(email=email).first():
            return "User already exists", 400
        user = User(email=email, password=generate_password_hash(pwd))
        db.session.add(user)
        db.session.commit()
        return redirect(url_for("main.login"))
    return render_template("register.html")


@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        pwd = request.form.get("password")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, pwd):
            session["user_id"] = user.id
            session["email"] = user.email

            # G5: Audit log login
            log = AuditLog(actor_id=user.id, action="login", document_id=0)
            db.session.add(log)
            db.session.commit()

            return redirect(url_for("main.index"))
        return "Invalid credentials", 401
    return render_template("login.html")


@main_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("main.login"))


@main_bp.route("/", methods=["GET", "POST"])
def index():
    if "user_id" not in session:
        return redirect(url_for("main.login"))

    user_id = session["user_id"]

    if request.method == "POST":
        title = request.form.get("title")
        file = request.files.get("file")
        if file and title:
            filename = secure_filename(file.filename)
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            file.save(filepath)

            new_doc = Document(title=title, filename=filename, owner_id=user_id)
            db.session.add(new_doc)
            db.session.flush()

            log = AuditLog(actor_id=user_id, action="upload", document_id=new_doc.id)
            db.session.add(log)
            db.session.commit()
            

    owned_docs = Document.query.filter_by(owner_id=user_id).all()
    shared_docs = (
        db.session.query(Document, DocumentShare.permission)
        .join(DocumentShare, Document.id == DocumentShare.document_id)
        .filter(DocumentShare.user_id == user_id)
        .all()
    )

    return render_template(
        "index.html", owned_docs=owned_docs, shared_docs=shared_docs
    )


@main_bp.route("/share", methods=["POST"])
def share_document():
    if "user_id" not in session:
        return redirect(url_for("main.login"))

    doc_id = int(request.form.get("document_id"))
    target_email = request.form.get("target_email")
    permission = request.form.get("permission")

    doc = Document.query.get_or_404(doc_id)

    if doc.owner_id != session["user_id"]:
        abort(403)

    target_user = User.query.filter_by(email=target_email).first()
    if not target_user:
        return "Target user not found", 404

    share = DocumentShare(
        user_id=target_user.id, document_id=doc.id, permission=permission
    )
    db.session.add(share)

    log = AuditLog(
        actor_id=session["user_id"], action="share", document_id=doc.id
    )
    db.session.add(log)
    db.session.commit()

    return redirect(url_for("main.index"))


@main_bp.route("/revoke", methods=["POST"])
def revoke_document():
    if "user_id" not in session:
        return redirect(url_for("main.login"))

    share_id = int(request.form.get("share_id"))
    share = DocumentShare.query.get_or_404(share_id)
    doc = Document.query.get_or_404(share.document_id)

    if doc.owner_id != session["user_id"]:
        abort(403)

    db.session.delete(share)

    log = AuditLog(
        actor_id=session["user_id"], action="revoke", document_id=doc.id
    )
    db.session.add(log)
    db.session.commit()

    return redirect(url_for("main.index"))


@main_bp.route("/view/<int:doc_id>")
def view_document(doc_id):
    if "user_id" not in session:
        return redirect(url_for("main.login"))

    user_id = session["user_id"]
    doc = Document.query.get_or_404(doc_id)

    is_owner = doc.owner_id == user_id
    share = DocumentShare.query.filter_by(
        document_id=doc.id, user_id=user_id
    ).first()

    if not (is_owner or share):
        abort(403)

    log = AuditLog(actor_id=user_id, action="view", document_id=doc.id)
    db.session.add(log)
    db.session.commit()

    return render_template("view.html", doc=doc)


@main_bp.route("/download/<int:doc_id>")
def download_document(doc_id):
    if "user_id" not in session:
        return redirect(url_for("main.login"))

    user_id = session["user_id"]
    doc = Document.query.get_or_404(doc_id)

    share = DocumentShare.query.filter_by(
        document_id=doc.id, user_id=user_id
    ).first()

    if doc.owner_id != user_id and not (
        share and share.permission == "download"
    ):
        abort(403)

    log = AuditLog(actor_id=user_id, action="download", document_id=doc.id)
    db.session.add(log)
    db.session.commit()

    from flask import send_file
    filepath = os.path.join("private_storage", doc.filename)
    return send_file(filepath, as_attachment=True)

   


@main_bp.route("/audit")
def audit_logs():
    if "user_id" not in session:
        return redirect(url_for("main.login"))

    owned_doc_ids = [
        d.id
        for d in Document.query.filter_by(owner_id=session["user_id"]).all()
    ]
    logs = (
        AuditLog.query.filter(AuditLog.document_id.in_(owned_doc_ids))
        .order_by(AuditLog.timestamp.desc())
        .all()
    )

    return render_template("audit.html", logs=logs)