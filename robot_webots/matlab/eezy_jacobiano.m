function [J, detJ, w] = eezy_jacobiano(q, P)
%EEZY_JACOBIANO  Jacobiano de posicion 3x3 analitico:  pdot = J(q) * qdot.
%   [J, detJ, w] = eezy_jacobiano(q, P)
%   detJ = -L1*L2*sin(q3)*r   (r = distancia horizontal del TCP al eje de la base)
%   w    = manipulabilidad de Yoshikawa = sqrt(det(J*J'))
if nargin < 2, P = eezy_parametros(); end
q1 = q(1); q2 = q(2); q3 = q(3);
s1 = sin(q1); c1 = cos(q1);
r   = P.L1*cos(q2) + P.L2*cos(q2+q3) + P.offx;
dr2 = -P.L1*sin(q2) - P.L2*sin(q2+q3);
dr3 = -P.L2*sin(q2+q3);
dz2 =  P.L1*cos(q2) + P.L2*cos(q2+q3);
dz3 =  P.L2*cos(q2+q3);
J = [ -r*s1 + P.d4*c1,  dr2*c1,  dr3*c1;
       r*c1 + P.d4*s1,  dr2*s1,  dr3*s1;
       0,               dz2,     dz3   ];
detJ = det(J);
w = sqrt(max(0, det(J*J')));
end
