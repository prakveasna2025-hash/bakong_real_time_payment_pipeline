# 1. Interview takeaways:

"How do you document design decisions?" → ADRs: context, decision, consequences; numbered and dated.

"Why 15.6 rather than 16 GB?" → nominal 16 GB minus hardware-reserved memory the OS cannot address — normal on every machine.

"What's your hardware constraint and what does it force?" → meets the minimum with no headroom, so fallbacks (Redpanda, lower event rate) stay as contingency.


