01 - Forecasting 

#Handwritten Notes:

Decision statement: How many barrels of oil should OGDC commit weekly and how many barrels it should keep in storage/flexible.

Forecast Method Notes:
Two forecast methods have been selected based on there MAD, MAPE, WAPE, Bias and Tracking signal.
Holt-Winters: This method is able to forecast seasonality well as well as having a very low bias and TS of 1.41 but it is unable to correctly forecast events due to which its MAPE% is around 7.48%
Trend+Event Regression: This method has the lowest MAPE of all the models at 4.59% however it has the highest bias and a TS of 12, meaning it under forecasted all of the 12 weeks.
Decision: Instead of using one method, a new method which consist of the weighted average of both models will be used at a weight of 50/50.
Limitations/Misses:
Miss 1: The largest error was of 31319 barrels, due to being an exceptional event (Maritime Chokepoint)
Miss 2: The Error was of 30988 barrels, due to being an exceptional event (Maritime Chokepoint)
Miss 3: The Error was of 27218 barrels, due to an event flag
Miss 4: Relatively low error of 14166 barrels, seasonal event
Miss 5: Relatively low error of 12505 barrels, seasonal event

Regression Notes:
Promo: A promo week is associated with about 27,400 more barrels per week, so plan roughly that much extra tanker and storage capacity when one is scheduled.
Event: An event is associated with approximately -/+15,911 barrels per week, depending on the event whether its a maritime supply disruption or a transport strike etc.
Fuel Demand Index: Fuel demand index is associated with +636 barrels for one index point increase in the fuel demand.

Stress Test Notes:
•	Demand 10% higher: We’d sell about 278,000 extra barrels (PKR 6.7bn), and the 10% flexible capacity covers it, so the plan holds.
•	Demand 10% lower: We’d sell 278,000 fewer barrels, but we only committed 90%, so nothing is stranded and the plan holds.
•	Demand 20% higher: About 278,000 barrels (PKR 6.7bn) of demand goes unserved, so we’d need spot supply or extra capacity.
•	Demand 20% lower: About 278,000 barrels (PKR 6.7bn) is left unsold, so we’d need storage or spot sales.
•	Event effect twice as strong: About 191,000 extra barrels (PKR 4.6bn), which is manageable.
•	Promo effect twice as strong: About 82,000 extra barrels (PKR 2.0bn), which is minor.
•	Strike or shutdown for 2 weeks: About 100,000 barrels (PKR 2.4bn) lost, using about a third of our flexible cushion.
•	Oil price moves US$5 a barrel: Revenue changes by about PKR 3.9bn over 12 weeks, and volume flexibility can’t protect against it.
What it means for the model: A 10% miss is about 1.7 times our normal forecast error, so the plan is built to survive more than the model usually gets wrong.
The decision: Commit 80% firm, keep 20% flexible, and reforecast if demand misses the forecast by more than 10% for two weeks in a row.
With 20% flexibility the plan survives a 20% miss; the trade-off is committing 10 points less volume firmly.
AI Log:
Tools: Claude, NotebookLLM
Claude: Used to generate synthetic data, python prompts, research explanations regarding the assignment and company.
Manual checks:
-Noted incorrect demand patterns in crude oil, corrected by manually researching industry and annual reports of OGDC. Provided the chatbot with most recent annual report to generate accurate synthetic demand/Barrels.
-Generated errors for different forecast models, verified manually through excel.
NotebookLLM: Used to generate slide decks.
Manual checks:
-Manually provided the chatbot with own written notes and manually verified research files from claude to generate slide decks.
