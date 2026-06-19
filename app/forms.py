from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, TextAreaField, DateTimeField, SubmitField, PasswordField, BooleanField, FloatField, SelectField
from wtforms.validators import DataRequired, Email, Length, EqualTo, Optional
from datetime import datetime

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Remember Me')
    submit = SubmitField('Login')

class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=80)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Register')

class LostItemForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired()])
    description = TextAreaField('Description', validators=[DataRequired()])
    location = StringField('Location (address/area)', validators=[DataRequired()])
    latitude = FloatField('Latitude (optional)', validators=[Optional()])
    longitude = FloatField('Longitude (optional)', validators=[Optional()])
    date_occurred = DateTimeField('Date & Time', format='%Y-%m-%dT%H:%M', default=datetime.now, validators=[DataRequired()])
    image = FileField('Image', validators=[FileAllowed(['jpg','jpeg','png','gif'], 'Images only!')])
    submit = SubmitField('Report Lost Item')

class FoundItemForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired()])
    description = TextAreaField('Description', validators=[DataRequired()])
    location = StringField('Location Found', validators=[DataRequired()])
    latitude = FloatField('Latitude (optional)', validators=[Optional()])
    longitude = FloatField('Longitude (optional)', validators=[Optional()])
    date_occurred = DateTimeField('Date & Time', format='%Y-%m-%dT%H:%M', default=datetime.now, validators=[DataRequired()])
    pickup_location = StringField('Pickup Location', validators=[DataRequired()])
    contact_info = StringField('Contact Info', validators=[DataRequired()])
    instructions = TextAreaField('Instructions for Owner')
    image = FileField('Image', validators=[FileAllowed(['jpg','jpeg','png','gif'], 'Images only!')])
    submit = SubmitField('Report Found Item')

class AdminMatchForm(FlaskForm):
    status = SelectField('Status', choices=[('pending','Pending'),('accepted','Accepted'),('resolved','Resolved'),('rejected','Rejected')], validators=[DataRequired()])
    admin_notes = TextAreaField('Admin Notes')
    submit = SubmitField('Update')


class ContactForm(FlaskForm):
    subject = StringField('Subject', validators=[DataRequired(), Length(max=200)])
    message = TextAreaField('Message', validators=[DataRequired()])
    submit = SubmitField('Send Message')
