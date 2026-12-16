import { Redirect } from 'expo-router';

/** Root entry — send to login; login redirects to tabs when session exists. */
export default function Index() {
  return <Redirect href="/login" />;
}
