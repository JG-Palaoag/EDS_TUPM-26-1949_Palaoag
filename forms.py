from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp, ValidationError

from models import User


class RegistrationForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(message="Enter a valid email address."),
                                             Length(max=254)])
    password = PasswordField("Password", validators=[
        DataRequired(), Length(min=8, max=128, message="Use 8 to 128 characters."),
        Regexp(r"^(?=.*[A-Za-z])(?=.*\d).+$", message="Include at least one letter and one number.")])
    confirm = PasswordField("Confirm password", validators=[
        DataRequired(), EqualTo("password", message="Passwords do not match.")])
    submit = SubmitField("Create account")

    def validate_email(self, field):
        if User.query.filter_by(email=field.data.strip().lower()).first():
            raise ValidationError("An account with this email already exists.")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(message="Enter a valid email address.")])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign in")
