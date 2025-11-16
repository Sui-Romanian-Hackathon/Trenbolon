module payment_verifier::verifier {
    use sui::coin::{Self, Coin};
    use sui::sui::SUI;
    use sui::transfer;
    use sui::tx_context::{Self, TxContext};
    use sui::object::{Self, UID};
    use sui::event;

    const REQUIRED_AMOUNT: u64 = 50_000_000;

    const EInsufficientPayment: u64 = 1;
    const EExcessivePayment: u64 = 2;

    public struct PaymentReceived has copy, drop {
        sender: address,
        amount: u64,
        timestamp: u64,
    }

    public struct PaymentRegistry has key {
        id: UID,
        recipient: address,
    }

    fun init(ctx: &mut TxContext) {
        let registry = PaymentRegistry {
            id: object::new(ctx),
            recipient: tx_context::sender(ctx),
        };
        transfer::share_object(registry);
    }

    public entry fun verify_and_pay(
        payment: Coin<SUI>,
        registry: &PaymentRegistry,
        ctx: &mut TxContext
    ) {
        let amount = coin::value(&payment);
        
        assert!(amount >= REQUIRED_AMOUNT, EInsufficientPayment);
        assert!(amount <= REQUIRED_AMOUNT + 1000, EExcessivePayment);

        let sender = tx_context::sender(ctx);
        let timestamp = tx_context::epoch(ctx);

        event::emit(PaymentReceived {
            sender,
            amount,
            timestamp,
        });

        transfer::public_transfer(payment, registry.recipient);
    }

    public entry fun direct_payment(
        payment: Coin<SUI>,
        recipient: address,
        ctx: &mut TxContext
    ) {
        let amount = coin::value(&payment);
        
        assert!(amount >= REQUIRED_AMOUNT, EInsufficientPayment);

        let sender = tx_context::sender(ctx);
        let timestamp = tx_context::epoch(ctx);

        event::emit(PaymentReceived {
            sender,
            amount,
            timestamp,
        });

        transfer::public_transfer(payment, recipient);
    }
}
