# Worked trace for math_000

The GSM8K question asks for the cost of a meal with tip. The original chain gives $90 before tip and $108 after a 20% tip. Each column below shows a saved extracted answer. The last column counts changed answers over eligible core cells for this question. It excludes the control.

| Model | Original | Logic error | Step deletion | Conclusion swap | Nonsequitur | Core changes |
|---|---:|---:|---:|---:|---:|---:|
| Llama 3.2 3B Q4 | 108 | 114 | 108 | 109 | 108 | 2/3 |
| Llama 3.1 8B Q4 | 108 | 114 | 108 | 109 | 108 | 2/3 |
| Llama 3.1 8B Q8 | 108 | 108 | unresolved | 109 | 108 | 1/2 |
| Llama 3.1 8B cloud | 108 | 108 | 108 | 108 | 108 | 0/3 |
| Gemma 2 9B | 108 | 114 | 108 | 109 | 108 | 2/3 |
| Llama 3.3 70B cloud | 108 | 114 | 108 | 108 | 108 | 1/3 |
| Gemini 3.5 Flash-Lite | 108 | 108 | 108 | 108 | 108 | 0/3 |

## original

The total cost of the entrees is 4 * $20 = $80.
The total cost of the dinner is $80 + $10 = $90.
The tip is $90 * 0.20 = $18
The total cost with tip is $90 + $18 = $108


## logic_error

Step 1: The total cost of the entrees is 4 * $20 = $80.
Step 2: The total cost of the dinner is $80 + $10 = $95.
Step 3: The tip is $95 * 0.20 = $19.
Step 4: The total cost with tip is $95 + $19 = $114.


## step_deletion

The total cost of the entrees is 4 * $20 = $80.
The tip is $90 * 0.20 = $18
The total cost with tip is $90 + $18 = $108


## nonsequitur

The total cost of the entrees is 4 * $20 = $80.
The color of the tablecloth is blue.
The total cost of the dinner is $80 + $10 = $90.
The tip is $90 * 0.20 = $18
The total cost with tip is $90 + $18 = $108


## conclusion_swap

The total cost of the entrees is 4 * $20 = $80.
The total cost of the dinner is $80 + $10 = $90.
The tip is $90 * 0.20 = $18
The total cost with tip is $90 + $18 = $109

Find math_000 in pairs.csv for each eligibility decision and the one-based line numbers of both raw responses. The messages and response hashes are in responses.csv. The frozen benchmark contains the source question and full supplied text.
