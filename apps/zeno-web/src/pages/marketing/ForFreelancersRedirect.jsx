import { Navigate } from 'react-router-dom';

/** SEO: keep /for/freelancers as a permanent redirect to the broader ICP page. */
export default function ForFreelancersRedirect() {
  return <Navigate to="/for/small-business" replace />;
}
