globalThis.ProbeCases = [
  {
    "slug": "withdrawal",
    "icon": "wallet",
    "title": "Withdrawal limit",
    "brief": "A cash machine should pay the amount requested or the available balance, whichever is lower.",
    "names": [
      "Request",
      "Balance",
      "Paid"
    ],
    "samples": [
      [
        20,
        50,
        20
      ],
      [
        40,
        40,
        40
      ],
      [
        80,
        25,
        25
      ]
    ],
    "explanation": "With a request of 100 and a balance of 40, the rule allows paying 100. Only 40 should be paid.",
    "draft": "result ≤ x",
    "expected": "((x ≤ y) × (result ≡ x)) ⊎ ((y < x) × (result ≡ y))",
    "example": [
      100,
      40
    ],
    "id": "01"
  },
  {
    "slug": "shipping",
    "icon": "truck",
    "title": "Free shipping",
    "brief": "Orders at or above the threshold qualify for free shipping. Return 1 for free shipping and 0 otherwise.",
    "names": [
      "Order",
      "Threshold",
      "Free"
    ],
    "samples": [
      [
        25,
        50,
        0
      ],
      [
        60,
        50,
        1
      ],
      [
        80,
        25,
        1
      ]
    ],
    "explanation": "At the exact threshold of 50, the rule allows charging for shipping. Only 1 should be legal.",
    "draft": "((y ≤ x) × (result ≡ 1)) ⊎ ((x ≤ y) × (result ≡ 0))",
    "expected": "((y ≤ x) × (result ≡ 1)) ⊎ ((x < y) × (result ≡ 0))",
    "example": [
      50,
      50
    ],
    "id": "05"
  },
  {
    "slug": "scores",
    "icon": "trophy",
    "title": "Tied scores",
    "brief": "Return 1 if player A wins, 2 if player B wins and 0 when the scores are tied.",
    "names": [
      "Score A",
      "Score B",
      "Winner"
    ],
    "samples": [
      [
        30,
        20,
        1
      ],
      [
        12,
        28,
        2
      ],
      [
        7,
        2,
        1
      ]
    ],
    "explanation": "When both scores are 18, the rule allows no result at all. A tie should return 0.",
    "draft": "((y < x) × (result ≡ 1)) ⊎ ((x < y) × (result ≡ 2))",
    "expected": "(((y < x) × (result ≡ 1)) ⊎ ((x < y) × (result ≡ 2))) ⊎ ((x ≡ y) × (result ≡ 0))",
    "example": [
      18,
      18
    ],
    "id": "14"
  },
  {
    "slug": "expiry",
    "icon": "clock",
    "title": "Pass expiry",
    "brief": "A pass is valid only before its expiration time. Return 1 for a valid pass and 0 otherwise.",
    "names": [
      "Time",
      "Expiry",
      "Valid"
    ],
    "samples": [
      [
        1,
        4,
        1
      ],
      [
        3,
        8,
        1
      ],
      [
        20,
        10,
        0
      ]
    ],
    "explanation": "At time 12, a pass expiring at 12 should already be invalid. The proposed rule still accepts it.",
    "draft": "((x ≤ y) × (result ≡ 1)) ⊎ ((y < x) × (result ≡ 0))",
    "expected": "((x < y) × (result ≡ 1)) ⊎ ((y ≤ x) × (result ≡ 0))",
    "example": [
      12,
      12
    ],
    "id": "17"
  },
  {
    "slug": "retry",
    "icon": "reset",
    "title": "Retry default",
    "brief": "Use the local retry limit if positive, then the global limit. When both are zero, allow three retries.",
    "names": [
      "Local",
      "Global",
      "Retries"
    ],
    "samples": [
      [
        2,
        5,
        2
      ],
      [
        0,
        4,
        4
      ],
      [
        7,
        0,
        7
      ]
    ],
    "explanation": "Both limits are zero. The proposed rule requires no retries, but the default should be 3.",
    "draft": "((0 < x) × (result ≡ x)) ⊎ ((x ≡ 0) × (result ≡ y))",
    "expected": "((0 < x) × (result ≡ x)) ⊎ ((x ≡ 0) × (((0 < y) × (result ≡ y)) ⊎ ((y ≡ 0) × (result ≡ 3))))",
    "example": [
      0,
      0
    ],
    "id": "19"
  }
];
