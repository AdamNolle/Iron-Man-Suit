"""Which torso parts stay on the undershirt during a rear pickup.

The abdominal belt is a separate pre-worn group. G49 hand slings leave
their parked positions for pickup and are counted separately as carried.
"""
SHELLS=("Chest","Reactor","Entry","Back")
SHIRT_LIGHT=("C-R04","C-R05","C-R06","C-R08")
SHIRT_PADS=tuple("C-"+code+"-"+side for code in ("S40","S41","S46","C44") for side in "LR")
COLLAR=tuple(f"C-NK{i:02}" for i in range(1,8))
WORN=(*SHIRT_LIGHT,"C-Q01","C-Q02","C-Q05","C-Q09",*SHIRT_PADS,*COLLAR)
