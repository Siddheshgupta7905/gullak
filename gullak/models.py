from .clock import today as india_today
from datetime import date
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_MONEY = 100_000_000_000  # paise (INR 100 crore)
Money = Annotated[int, Field(strict=True, ge=0, le=MAX_MONEY)]
PositiveMoney = Annotated[int, Field(strict=True, gt=0, le=MAX_MONEY)]
Version = Annotated[int, Field(strict=True, ge=1)]

class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class Credentials(Model):
    username: Annotated[str, Field(min_length=3,max_length=32,pattern=r"^[a-zA-Z0-9_.-]+$")]
    password: Annotated[str, Field(min_length=12,max_length=128)]

    @field_validator("password", mode="before")
    @classmethod
    def password_exact(cls, value):
        # Password whitespace must not be silently canonicalised.
        if isinstance(value,str) and value != value.strip():
            raise ValueError("Password cannot start or end with whitespace.")
        return value

class Account(Model):
    name: Annotated[str, Field(min_length=1,max_length=70)]
    kind: Literal["card","loan"]
    balance: Money
    credit_limit: PositiveMoney | None = None
    due: Money
    due_date: date | None = None
    as_of: date

    @model_validator(mode="after")
    def consistency(self):
        if self.as_of > india_today():
            raise ValueError("Balance date cannot be in the future.")
        if self.kind == "card":
            if self.credit_limit is None: raise ValueError("Credit cards require a positive credit limit.")
            if self.due > self.balance: raise ValueError("Remaining card dues cannot exceed the outstanding balance.")
        elif self.credit_limit is not None:
            raise ValueError("A loan does not have a revolving credit limit.")
        if self.due and self.due_date is None:
            raise ValueError("Enter the due date for an unpaid obligation.")
        return self

class AccountEdit(Account):
    version: Version

class Payment(Model):
    version: Version
    amount: PositiveMoney
    paid_on: date
    balance: Money
    due: Money
    due_date: date | None = None
    as_of: date
    request_key: Annotated[str, Field(min_length=16,max_length=100,pattern=r"^[a-zA-Z0-9_-]+$")]

    @model_validator(mode="after")
    def consistency(self):
        if self.paid_on > india_today() or self.as_of > india_today():
            raise ValueError("Payment and balance dates cannot be in the future.")
        if self.as_of < self.paid_on:
            raise ValueError("The updated balance date must be on or after the payment.")
        if self.due and self.due_date is None:
            raise ValueError("Enter the due date for an unpaid obligation.")
        return self

class Score(Model):
    bureau: Literal["CIBIL","Experian","Equifax","CRIF High Mark"]
    score: Annotated[int, Field(strict=True,ge=300,le=900)]
    observed_on: date

    @field_validator("observed_on")
    @classmethod
    def not_future(cls, value):
        if value > india_today(): raise ValueError("Report date cannot be in the future.")
        return value

class Plan(Model):
    budget: Money
    target: Annotated[int, Field(strict=True,ge=1,le=100)]

class Review(Model):
    review_date: date | None

    @field_validator("review_date")
    @classmethod
    def not_future(cls, value):
        if value and value > india_today(): raise ValueError("Review date cannot be in the future.")
        return value

class DeleteAccount(Model):
    password: Annotated[str, Field(min_length=1,max_length=128)]

class PasswordChange(Model):
    current_password: Annotated[str, Field(min_length=12,max_length=128)]
    new_password: Annotated[str, Field(min_length=12,max_length=128)]

    @field_validator("current_password","new_password",mode="before")
    @classmethod
    def password_exact(cls, value):
        if isinstance(value,str) and value != value.strip():
            raise ValueError("Password cannot start or end with whitespace.")
        return value

    @model_validator(mode="after")
    def changed(self):
        if self.current_password == self.new_password:
            raise ValueError("Choose a password different from your current password.")
        return self
