import { PageHeader } from '../../components/Page';
import { ImpactFigures } from './ImpactFigures';

export default function AboutPage() {
  return (
    <div className="prose">
      <PageHeader title="About FoodBridge" />
      <p>
        Banquet halls, bakeries, grocers and families often end the day with good food they cannot
        use, while community kitchens and shelters nearby are planning tomorrow&apos;s meals.
        FoodBridge is a shared, accountable record that connects the two.
      </p>
      <h2>What it makes sure of</h2>
      <ul>
        <li>No charity is promised food that has already been allocated to someone else.</li>
        <li>Expired food cannot be requested or approved.</li>
        <li>Every change to a donation or request is kept in its history.</li>
        <li>Contact details are shared only after a request is approved.</li>
      </ul>
      <h2>Impact so far</h2>
      <ImpactFigures />
      <h2>The project</h2>
      <p>
        FoodBridge is a university object-oriented programming project. The business rules live in a
        Python domain model of users, donations and requests; the website you are using talks to it
        through a JSON API.
      </p>
    </div>
  );
}
