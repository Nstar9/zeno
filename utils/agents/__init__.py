"""The close agents.

Three jobs decide whether closing a month costs a reviewer twenty minutes or
four hours. Each is an agent here -- not a chat window, but work that happens
on a schedule and leaves a record:

    chase      Asks the customer for the receipts only they have, where they
               will see it, follows up, and stops.            (chase.py)
    questions  Turns every "what is this?" into one list with the likely
               answer already filled in, so the customer confirms rather than
               researches.                                     (questions.py)
    closer     Runs the month: matches, classifies, files what the customer's
               own history makes certain, runs the other two, and hands the
               reviewer a month with a brief instead of a pile.  (closer.py)

What the customer is asked, and what their answer changes, lives in asks.py,
because both the chase and the questions land in the same list.

Three limits hold for all of them:

**An agent never signs off and never waives.** Those are a reviewer's
judgments, and the value of a reviewed close is that a person made them.

**An agent never guesses on the customer's behalf.** It applies an answer only
when the customer's own past decisions make it certain; everything else is a
suggestion the customer confirms.

**Everything an agent changes is attributed to it** in the ledger, with the
rule it followed, so any number it touched can explain itself.
"""
