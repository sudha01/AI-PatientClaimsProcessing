"""`python -m claims.seed_policies` seeds the policy rules collection."""

from claims.policies import seed_default

if __name__ == "__main__":
    print(f"Seeded {seed_default()} policy rules into the policy_rules collection")
