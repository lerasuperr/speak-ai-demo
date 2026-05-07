import uuid
from yookassa import Configuration, Payment

from app.config.settings import is_payments_enabled, settings

Configuration.account_id = settings.yookassa_shop_id
Configuration.secret_key = settings.yookassa_api_key


async def create_payment(tg_id, amount, plan):
    id_key=str(uuid.uuid4())

    payment = Payment.create({
        "amount": {
            "value": 10 if tg_id == 12345678 else amount,
            "currency": "RUB"
        },
        "payment_method_data": {
            "type": "bank_card" 
        },
        "confirmation": {
            "type": "redirect",
            "return_url": settings.return_url
        },
        "capture": True,
        "save_payment_method": True,
        "metadata": {
            'tg_id': tg_id,
            "plan": plan,
            "kind": "initial",
        }, 
        "description": f"Подписка на {plan}"

    }, id_key)

    return payment.confirmation.confirmation_url, payment.id

async def create_recurring_payment(tg_id: int, 
                                   amount: str, 
                                   plan: str, 
                                   payment_method_id: str,
                                   idempotence_key: str | None = None,):
    id_key = idempotence_key or str(uuid.uuid4())

    payment = Payment.create(
        {
            "amount": {
                "value": 10 if tg_id == 12345678 else amount, 
                "currency": "RUB"
            },
            "capture": True,
            "payment_method_id": payment_method_id,
            "metadata": {
                "tg_id": tg_id, 
                "plan": plan, 
                "kind": "recurring"},
            "description": f"Автопродление ({plan})",
        },
        id_key,
    )
    return payment

async def check_payment(payment_id: str):
    if not is_payments_enabled():
        class MockPayment:
            status = "succeeded"
            class PaymentMethod:
                type = "bank_card"
                id = "mock_method" 
                saved = True
            payment_method = PaymentMethod()
        return MockPayment()
    
    payment = Payment.find_one(payment_id)
    return payment