from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file, session, g
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime
from io import BytesIO, StringIO
import csv

app = Flask(__name__)
app.config['SECRET_KEY'] = 'biblio-secret-key-2024-secure'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bibliography.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(200))
    department = db.Column(db.String(200))
    role = db.Column(db.String(20), default='user')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_admin(self):
        return self.role == 'admin'


class Author(db.Model):
    __tablename__ = 'authors'
    id = db.Column(db.Integer, primary_key=True)
    last_name = db.Column(db.String(100), nullable=False)
    first_name = db.Column(db.String(50))
    middle_name = db.Column(db.String(50))
    orcid = db.Column(db.String(20))
    email = db.Column(db.String(100))
    organization = db.Column(db.String(200))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    publications = db.relationship('Publication', secondary='publication_authors', back_populates='authors')

    def get_initials(self):
        initials = ''
        if self.first_name:
            initials += self.first_name[0] + '.'
        if self.middle_name:
            initials += self.middle_name[0] + '.'
        return initials

    def get_full_name(self):
        parts = [self.last_name]
        if self.first_name:
            parts.append(self.first_name)
        if self.middle_name:
            parts.append(self.middle_name)
        return ' '.join(parts)

    def get_short_name(self):
        return f"{self.last_name} {self.get_initials()}"


publication_authors = db.Table('publication_authors',
    db.Column('publication_id', db.Integer, db.ForeignKey('publications.id'), primary_key=True),
    db.Column('author_id', db.Integer, db.ForeignKey('authors.id'), primary_key=True),
    db.Column('order_num', db.Integer)
)


class Publication(db.Model):
    __tablename__ = 'publications'
    id = db.Column(db.Integer, primary_key=True)
    doc_type = db.Column(db.String(50), nullable=False)
    doc_kind = db.Column(db.String(50))
    pub_year = db.Column(db.Integer)
    pages_total = db.Column(db.Integer)
    pages_range = db.Column(db.String(50))
    language = db.Column(db.String(30), default='ru')
    title = db.Column(db.String(500))
    title_article = db.Column(db.String(500))
    source_title = db.Column(db.String(500))
    pub_place = db.Column(db.String(100))
    publisher = db.Column(db.String(200))
    volume = db.Column(db.String(50))
    issue = db.Column(db.String(50))
    number = db.Column(db.String(50))
    series_title = db.Column(db.String(200))
    doi = db.Column(db.String(100))
    url = db.Column(db.String(500))
    isbn = db.Column(db.String(20))
    issn = db.Column(db.String(20))
    udc = db.Column(db.String(20))
    bbk = db.Column(db.String(20))
    annotation = db.Column(db.Text)
    keywords = db.Column(db.String(500))
    spec_code = db.Column(db.String(50))
    research_area = db.Column(db.String(200))
    internal_class = db.Column(db.String(100))
    collective_author = db.Column(db.String(300))
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    authors = db.relationship('Author', secondary=publication_authors, back_populates='publications',
                             order_by='publication_authors.c.order_num')

    def get_bibliography_gost(self):
        parts = []
        
        if self.collective_author:
            parts.append(self.collective_author)
        elif self.authors:
            author_names = [a.get_short_name() for a in self.authors]
            if len(author_names) == 1:
                parts.append(author_names[0])
            elif len(author_names) == 2:
                parts.append(f"{author_names[0]}, {author_names[1]}")
            elif len(author_names) == 3:
                parts.append(f"{author_names[0]}, {author_names[1]}, {author_names[2]}")
            else:
                parts.append(f"{author_names[0]} [и др.]")
        
        if self.doc_type == 'article' and self.title_article:
            parts.append(self.title_article)
        else:
            parts.append(self.title)
        
        if self.doc_type == 'article' and self.title:
            parts.append(f"// {self.title}")
        
        if self.doc_type == 'article':
            if self.source_title:
                parts.append(self.source_title)
            if self.volume:
                parts.append(f"Т. {self.volume}")
            if self.issue:
                parts.append(f"Вып. {self.issue}")
            if self.number:
                parts.append(f"№ {self.number}")
            if self.pub_year:
                parts.append(f"— {self.pub_year}")
            if self.pages_range:
                parts.append(f"— С. {self.pages_range}")
        else:
            if self.pub_place and self.publisher:
                parts.append(f"— {self.pub_place} : {self.publisher}")
            elif self.publisher:
                if self.pub_place:
                    parts.append(f"— {self.pub_place} : {self.publisher}")
                else:
                    parts.append(f"— {self.publisher}")
            if self.pub_year:
                parts.append(f"— {self.pub_year}")
            if self.pages_total:
                parts.append(f"— {self.pages_total} с.")
        
        if self.doi:
            parts.append(f"— DOI: {self.doi}")
        
        return '. '.join(parts)

    def get_authors_display(self):
        if self.authors:
            names = [a.get_full_name() for a in self.authors]
            return ', '.join(names)
        return self.collective_author or 'Без автора'

    def get_doc_type_display(self):
        types = {
            'article': 'Статья',
            'book': 'Книга',
            'collection': 'Сборник',
            'thesis': 'Тезисы',
            'chapter': 'Глава книги',
            'report': 'Отчёт НИР',
            'preprint': 'Препринт',
            'translation': 'Перевод',
            'dissertation': 'Диссертация',
            'abstract': 'Автореферат'
        }
        return types.get(self.doc_type, self.doc_type)

    def get_doc_kind_display(self):
        kinds = {
            'central': 'Центральная печать',
            'local': 'Местная печать',
            'international': 'Международная печать'
        }
        return kinds.get(self.doc_kind, self.doc_kind)


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Пожалуйста, войдите в систему', 'warning')
            return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Пожалуйста, войдите в систему', 'warning')
            return redirect(url_for('login', next=request.url))
        user = User.query.get(session['user_id'])
        if not user or not user.is_admin():
            flash('У вас нет прав для выполнения этого действия', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function


@app.before_request
def load_current_user():
    g.user = None
    if 'user_id' in session:
        g.user = User.query.get(session['user_id'])


def create_sample_data():
    if Publication.query.count() == 0:
        if User.query.count() == 0:
            admin = User(
                username='admin',
                email='admin@organization.ru',
                full_name='Администратор',
                department='Администрация',
                role='admin'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            
            user = User(
                username='user',
                email='user@organization.ru',
                full_name='Иванов Иван Иванович',
                department='Научный отдел',
                role='user'
            )
            user.set_password('user123')
            db.session.add(user)
            db.session.commit()
        
        admin_user = User.query.filter_by(role='admin').first()
        
        authors_data = [
            Author(last_name='Иванов', first_name='Иван', middle_name='Иванович', organization='Институт математики'),
            Author(last_name='Петрова', first_name='Мария', middle_name='Сергеевна', organization='Институт физики'),
            Author(last_name='Сидоров', first_name='Алексей', middle_name='Петрович', organization='Институт химии'),
            Author(last_name='Козлова', first_name='Елена', middle_name='Николаевна', organization='Институт биологии'),
        ]
        for a in authors_data:
            db.session.add(a)
        db.session.commit()

        publications_data = [
            Publication(
                doc_type='article', doc_kind='central', pub_year=2024,
                title='Журнал экспериментальной физики', source_title='ЖЭФ',
                volume='45', issue='3', pages_range='124-138',
                title_article='Методы квантовой механики в задачах оптимизации',
                authors=[authors_data[0], authors_data[1]],
                doi='10.1234/jep.2024.001', udc='530.1', keywords='квантовая механика, оптимизация'
            ),
            Publication(
                doc_type='book', doc_kind='central', pub_year=2023,
                title='Введение в теорию искусственного интеллекта',
                pub_place='Москва', publisher='Наука', pages_total=450,
                authors=[authors_data[2]],
                isbn='978-5-02-012345-6', udc='004.8', keywords='ИИ, машинное обучение, нейросети'
            ),
            Publication(
                doc_type='thesis', doc_kind='international', pub_year=2024,
                title='Материалы международной конференции по биоинформатике',
                title_article='Алгоритмы анализа геномных последовательностей',
                pub_place='Берлин', publisher='Springer', pages_range='89-92',
                authors=[authors_data[3]],
                doi='10.1007/conf.2024.bio', keywords='биоинформатика, геномика'
            ),
            Publication(
                doc_type='collection', doc_kind='local', pub_year=2023,
                title='Сборник трудов молодых учёных',
                pub_place='Новосибирск', publisher='НГУ', pages_total=320,
                collective_author='Новосибирский государственный университет',
                keywords='молодые учёные, исследования'
            ),
            Publication(
                doc_type='chapter', doc_kind='central', pub_year=2024,
                title='Нанотехнологии: современное состояние и перспективы',
                title_article='Углеродные наноматериалы: свойства и применение',
                pub_place='Санкт-Петербург', publisher='Политехника', pages_range='56-89',
                authors=[authors_data[0], authors_data[2]],
                isbn='978-5-7325-0987-4', keywords='нанотехнологии, углерод, наноматериалы'
            ),
        ]
        for p in publications_data:
            db.session.add(p)
        db.session.commit()


@app.route('/')
def index():
    total_count = Publication.query.count()
    year_count = Publication.query.filter_by(pub_year=datetime.now().year).count()
    user_count = User.query.filter_by(is_active=True).count()
    
    doc_type_counts = db.session.query(
        Publication.doc_type, db.func.count(Publication.id)
    ).group_by(Publication.doc_type).all()
    
    recent_publications = Publication.query.order_by(Publication.created_at.desc()).limit(5).all()
    
    years_data = db.session.query(
        Publication.pub_year, db.func.count(Publication.id)
    ).filter(Publication.pub_year.isnot(None)).group_by(Publication.pub_year).order_by(Publication.pub_year.desc()).limit(10).all()
    
    years_data_list = list(reversed(years_data))
    
    return render_template('index.html', 
                         total_count=total_count,
                         year_count=year_count,
                         user_count=user_count,
                         doc_type_counts=doc_type_counts,
                         recent_publications=recent_publications,
                         years_data=years_data_list)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            if not user.is_active:
                flash('Ваш аккаунт деактивирован. Обратитесь к администратору.', 'danger')
                return render_template('login.html')
            
            session['user_id'] = user.id
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            flash(f'Добро пожаловать, {user.full_name or user.username}!', 'success')
            next_url = request.args.get('next')
            return redirect(next_url if next_url else url_for('index'))
        else:
            flash('Неверное имя пользователя или пароль', 'danger')
    
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        password_confirm = request.form.get('password_confirm')
        full_name = request.form.get('full_name')
        department = request.form.get('department')
        
        if password != password_confirm:
            flash('Пароли не совпадают', 'danger')
            return render_template('register.html')
        
        if User.query.filter_by(username=username).first():
            flash('Пользователь с таким именем уже существует', 'danger')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Пользователь с таким email уже существует', 'danger')
            return render_template('register.html')
        
        user = User(
            username=username,
            email=email,
            full_name=full_name,
            department=department,
            role='user'
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Регистрация успешна! Теперь вы можете войти.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')


@app.route('/profile')
@login_required
def profile():
    user = g.user
    
    my_publications = Publication.query.filter_by(created_by=user.id).order_by(Publication.created_at.desc()).all()
    
    total_user_pubs = len(my_publications)
    user_year_count = Publication.query.filter_by(created_by=user.id, pub_year=datetime.now().year).count()
    
    return render_template('profile.html', 
                         user=user,
                         publications=my_publications,
                         total_count=total_user_pubs,
                         year_count=user_year_count)


@app.route('/journal')
def journal():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    query = Publication.query
    
    year = request.args.get('year', type=int)
    doc_type = request.args.get('doc_type')
    doc_kind = request.args.get('doc_kind')
    search = request.args.get('search', '')
    author_filter = request.args.get('author', '')
    
    if year:
        query = query.filter(Publication.pub_year == year)
    if doc_type:
        query = query.filter(Publication.doc_type == doc_type)
    if doc_kind:
        query = query.filter(Publication.doc_kind == doc_kind)
    if search:
        search_filter = Publication.title.ilike(f'%{search}%')
        search_filter = db.or_(
            search_filter,
            Publication.title_article.ilike(f'%{search}%'),
            Publication.source_title.ilike(f'%{search}%')
        )
        query = query.filter(search_filter)
    if author_filter:
        query = query.join(Publication.authors).filter(
            db.or_(
                Author.last_name.ilike(f'%{author_filter}%'),
                Author.first_name.ilike(f'%{author_filter}%')
            )
        )
    
    query = query.order_by(Publication.created_at.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    years = db.session.query(Publication.pub_year).filter(
        Publication.pub_year.isnot(None)
    ).distinct().order_by(Publication.pub_year.desc()).all()
    years = [y[0] for y in years]
    
    return render_template('journal.html',
                         pagination=pagination,
                         current_page=page,
                         years=years,
                         filters={'year': year, 'doc_type': doc_type, 'doc_kind': doc_kind, 'search': search, 'author': author_filter})


@app.route('/record/new', methods=['GET', 'POST'])
@login_required
def new_record():
    if request.method == 'POST':
        doc_type = request.form.get('doc_type')
        title = request.form.get('title') or ''
        title_article = request.form.get('title_article') or ''
        
        if not doc_type:
            flash('Выберите тип документа', 'danger')
            return render_template('record_form.html', publication=None)
        
        if not title_article and not title:
            flash('Укажите название документа', 'danger')
            return render_template('record_form.html', publication=None)
        
        try:
            pub = Publication(
                doc_type=doc_type,
                doc_kind=request.form.get('doc_kind'),
                pub_year=request.form.get('pub_year', type=int),
                pages_total=request.form.get('pages_total', type=int),
                pages_range=request.form.get('pages_range'),
                language=request.form.get('language'),
                title=request.form.get('title'),
                title_article=request.form.get('title_article'),
                source_title=request.form.get('source_title'),
                pub_place=request.form.get('pub_place'),
                publisher=request.form.get('publisher'),
                volume=request.form.get('volume'),
                issue=request.form.get('issue'),
                number=request.form.get('number'),
                series_title=request.form.get('series_title'),
                doi=request.form.get('doi'),
                url=request.form.get('url'),
                isbn=request.form.get('isbn'),
                issn=request.form.get('issn'),
                udc=request.form.get('udc'),
                bbk=request.form.get('bbk'),
                annotation=request.form.get('annotation'),
                keywords=request.form.get('keywords'),
                spec_code=request.form.get('spec_code'),
                research_area=request.form.get('research_area'),
                internal_class=request.form.get('internal_class'),
                collective_author=request.form.get('collective_author'),
                created_by=session.get('user_id')
            )
            
            author_count = int(request.form.get('author_count', 0))
            for i in range(author_count):
                last_name = request.form.get(f'author_last_name_{i}')
                if last_name:
                    author = Author(
                        last_name=last_name,
                        first_name=request.form.get(f'author_first_name_{i}'),
                        middle_name=request.form.get(f'author_middle_name_{i}'),
                        orcid=request.form.get(f'author_orcid_{i}'),
                        email=request.form.get(f'author_email_{i}'),
                        organization=request.form.get(f'author_organization_{i}')
                    )
                    db.session.add(author)
                    db.session.flush()
                    pub.authors.append(author)
            
            db.session.add(pub)
            db.session.commit()
            flash('Запись успешно добавлена', 'success')
            return redirect(url_for('journal'))
        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при добавлении записи: {str(e)}', 'danger')
    
    return render_template('record_form.html', publication=None)


@app.route('/record/<int:id>')
def view_record(id):
    pub = Publication.query.get_or_404(id)
    return render_template('record_view.html', publication=pub)


@app.route('/record/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_record(id):
    pub = Publication.query.get_or_404(id)
    
    if request.method == 'POST':
        doc_type = request.form.get('doc_type')
        title = request.form.get('title') or ''
        title_article = request.form.get('title_article') or ''
        
        if not doc_type:
            flash('Выберите тип документа', 'danger')
            return render_template('record_form.html', publication=pub)
        
        if not title_article and not title:
            flash('Укажите название документа', 'danger')
            return render_template('record_form.html', publication=pub)
        
        try:
            pub.doc_type = doc_type
            pub.doc_kind = request.form.get('doc_kind')
            pub.pub_year = request.form.get('pub_year', type=int)
            pub.pages_total = request.form.get('pages_total', type=int)
            pub.pages_range = request.form.get('pages_range')
            pub.language = request.form.get('language')
            pub.title = request.form.get('title')
            pub.title_article = request.form.get('title_article')
            pub.source_title = request.form.get('source_title')
            pub.pub_place = request.form.get('pub_place')
            pub.publisher = request.form.get('publisher')
            pub.volume = request.form.get('volume')
            pub.issue = request.form.get('issue')
            pub.number = request.form.get('number')
            pub.series_title = request.form.get('series_title')
            pub.doi = request.form.get('doi')
            pub.url = request.form.get('url')
            pub.isbn = request.form.get('isbn')
            pub.issn = request.form.get('issn')
            pub.udc = request.form.get('udc')
            pub.bbk = request.form.get('bbk')
            pub.annotation = request.form.get('annotation')
            pub.keywords = request.form.get('keywords')
            pub.spec_code = request.form.get('spec_code')
            pub.research_area = request.form.get('research_area')
            pub.internal_class = request.form.get('internal_class')
            pub.collective_author = request.form.get('collective_author')
            
            for author in pub.authors:
                pub.authors.remove(author)
            
            author_count = int(request.form.get('author_count', 0))
            for i in range(author_count):
                last_name = request.form.get(f'author_last_name_{i}')
                if last_name:
                    author = Author(
                        last_name=last_name,
                        first_name=request.form.get(f'author_first_name_{i}'),
                        middle_name=request.form.get(f'author_middle_name_{i}'),
                        orcid=request.form.get(f'author_orcid_{i}'),
                        email=request.form.get(f'author_email_{i}'),
                        organization=request.form.get(f'author_organization_{i}')
                    )
                    db.session.add(author)
                    db.session.flush()
                    pub.authors.append(author)
            
            db.session.commit()
            flash('Запись успешно обновлена', 'success')
            return redirect(url_for('view_record', id=pub.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при обновлении записи: {str(e)}', 'danger')
    
    return render_template('record_form.html', publication=pub)


@app.route('/record/<int:id>/delete', methods=['POST'])
@login_required
def delete_record(id):
    pub = Publication.query.get_or_404(id)
    try:
        db.session.delete(pub)
        db.session.commit()
        flash('Запись успешно удалена', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при удалении записи: {str(e)}', 'danger')
    return redirect(url_for('journal'))


@app.route('/print', methods=['GET', 'POST'])
def print_cards():
    if request.method == 'POST':
        ids = request.form.getlist('record_ids')
        if ids:
            publications = Publication.query.filter(Publication.id.in_(ids)).all()
        else:
            publications = []
        return render_template('print_preview.html', publications=publications)
    
    ids = request.args.get('ids', '')
    search_query = request.args.get('search', '')
    
    if search_query:
        all_publications = Publication.query.filter(
            db.or_(
                Publication.title.ilike(f'%{search_query}%'),
                Publication.title_article.ilike(f'%{search_query}%'),
                Publication.source_title.ilike(f'%{search_query}%')
            )
        ).all()
    else:
        all_publications = Publication.query.all()
    
    selected_ids = []
    if ids:
        id_list = [int(i) for i in ids.split(',')]
        publications = Publication.query.filter(Publication.id.in_(id_list)).all()
        selected_ids = [str(i) for i in id_list]
    else:
        publications = []
    
    return render_template('print.html', 
                          publications=publications,
                          all_publications=all_publications,
                          selected_ids=selected_ids)


@app.route('/export')
def export():
    format_type = request.args.get('format', 'csv')
    ids = request.args.get('ids', '')
    
    if ids:
        id_list = [int(i) for i in ids.split(',')]
        publications = Publication.query.filter(Publication.id.in_(id_list)).all()
    else:
        publications = Publication.query.all()
    
    if format_type == 'csv':
        return export_csv(publications)
    elif format_type == 'bibtex':
        return export_bibtex(publications)
    elif format_type == 'docx':
        return export_docx(publications)
    
    return redirect(url_for('journal'))


def export_csv(publications):
    output = StringIO()
    writer = csv.writer(output, delimiter=';')
    writer.writerow([
        'ID', 'Тип', 'Вид издания', 'Год', 'Авторы', 'Название', 
        'Название статьи', 'Источник', 'Место', 'Издательство',
        'Страницы', 'DOI', 'ISBN', 'УДК', 'ББК', 'Ключевые слова'
    ])
    
    for p in publications:
        writer.writerow([
            p.id, p.get_doc_type_display(), p.get_doc_kind_display(),
            p.pub_year, p.get_authors_display(), p.title,
            p.title_article or '', p.source_title or '',
            p.pub_place or '', p.publisher or '',
            p.pages_range or '', p.doi or '', p.isbn or '',
            p.udc or '', p.bbk or '', p.keywords or ''
        ])
    
    output.seek(0)
    return send_file(
        BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'bibliography_{datetime.now().strftime("%Y%m%d")}.csv'
    )


def export_bibtex(publications):
    output = StringIO()
    for p in publications:
        entry_type = 'article' if p.doc_type == 'article' else 'book' if p.doc_type == 'book' else 'misc'
        key = f"{p.authors[0].last_name.lower()}{p.pub_year}" if p.authors else f"unknown{p.pub_year}"
        
        output.write(f"@{entry_type}{{{{{key}}}}},\n")
        if p.authors:
            authors_str = ' and '.join([a.get_full_name() for a in p.authors])
            output.write(f"  author = {{{authors_str}}},\n")
        if p.title:
            output.write(f"  title = {{{p.title}}},\n")
        if p.pub_year:
            output.write(f"  year = {{{p.pub_year}}},\n")
        if p.source_title:
            output.write(f"  journal = {{{p.source_title}}},\n")
        if p.volume:
            output.write(f"  volume = {{{p.volume}}},\n")
        if p.pages_range:
            output.write(f"  pages = {{{p.pages_range}}},\n")
        if p.doi:
            output.write(f"  doi = {{{p.doi}}},\n")
        if p.isbn:
            output.write(f"  isbn = {{{p.isbn}}},\n")
        if p.publisher:
            output.write(f"  publisher = {{{p.publisher}}},\n")
        if p.pub_place:
            output.write(f"  address = {{{p.pub_place}}},\n")
        output.write("}\n\n")
    
    output.seek(0)
    return send_file(
        BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/plain',
        as_attachment=True,
        download_name=f'bibliography_{datetime.now().strftime("%Y%m%d")}.bib'
    )


def export_docx(publications):
    try:
        from docx import Document
        from docx.shared import Pt, Inches
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        
        doc = Document()
        doc.add_heading('Библиографический список', 0)
        
        for i, p in enumerate(publications, 1):
            p_text = p.get_bibliography_gost()
            para = doc.add_paragraph()
            para.paragraph_format.left_indent = Inches(0.5)
            para.add_run(f"{i}. {p_text}")
        
        output = BytesIO()
        doc.save(output)
        output.seek(0)
        
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            as_attachment=True,
            download_name=f'bibliography_{datetime.now().strftime("%Y%m%d")}.docx'
        )
    except ImportError:
        flash('Ошибка: модуль python-docx не установлен', 'danger')
        return redirect(url_for('journal'))


@app.route('/search')
def search():
    query = request.args.get('q', '')
    if query:
        results = Publication.query.filter(
            db.or_(
                Publication.title.ilike(f'%{query}%'),
                Publication.title_article.ilike(f'%{query}%'),
                Publication.source_title.ilike(f'%{query}%')
            )
        ).limit(50).all()
    else:
        results = []
    return render_template('search_results.html', results=results, query=query)


@app.route('/api/records')
def api_records():
    ids = request.args.get('ids')
    if ids:
        id_list = [int(i) for i in ids.split(',') if i.strip().isdigit()]
        records = Publication.query.filter(Publication.id.in_(id_list)).all()
    else:
        records = Publication.query.all()
    return jsonify([{
        'id': p.id,
        'title': p.title,
        'title_article': p.title_article,
        'authors': p.get_authors_display(),
        'doc_type': p.get_doc_type_display(),
        'pub_year': p.pub_year,
        'source': p.source_title
    } for p in records])


@app.route('/api/record/<int:id>')
def api_record(id):
    pub = Publication.query.get_or_404(id)
    return jsonify({
        'id': pub.id,
        'doc_type': pub.doc_type,
        'doc_kind': pub.doc_kind,
        'pub_year': pub.pub_year,
        'title': pub.title,
        'title_article': pub.title_article,
        'source_title': pub.source_title,
        'authors': [{'id': a.id, 'name': a.get_full_name()} for a in pub.authors],
        'bibliography': pub.get_bibliography_gost()
    })


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        create_sample_data()
    app.run(debug=True, port=5000)
