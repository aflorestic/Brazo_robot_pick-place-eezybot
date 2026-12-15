function p = eezy_directa_cerrada(q, P)
%EEZY_DIRECTA_CERRADA  Posicion del TCP con la formula cerrada (sirve para comprobar la tabla DH).
%   r = L1 c2 + L2 c23 + a4 cos(phi4)
%   x = r c1 + d4 s1,  y = r s1 - d4 c1,  z = d1 + L1 s2 + L2 s23 + a4 sin(phi4)
if nargin < 2, P = eezy_parametros(); end
q1 = q(1); q2 = q(2); q3 = q(3);
r = P.L1*cos(q2) + P.L2*cos(q2+q3) + P.offx;
z = P.d1 + P.L1*sin(q2) + P.L2*sin(q2+q3) + P.offz;
p = [ r*cos(q1) + P.d4*sin(q1);
      r*sin(q1) - P.d4*cos(q1);
      z ];
end
