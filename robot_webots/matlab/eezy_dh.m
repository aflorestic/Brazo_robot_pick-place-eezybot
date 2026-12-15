function DH = eezy_dh(q, P)
%EEZY_DH  Tabla Denavit-Hartenberg (convencion estandar) del EEZYbotARM.
%   DH = eezy_dh(q, P) devuelve una matriz 4x4 con filas [theta d a alpha].
%   La fila 4 es la articulacion PASIVA del paralelogramo: theta4 = -(q2+q3) + phi4,
%   que mantiene la pinza siempre horizontal.
if nargin < 2, P = eezy_parametros(); end
q1 = q(1); q2 = q(2); q3 = q(3);
DH = [ q1,                    P.d1, 0,    pi/2;
       q2,                    0,    P.L1, 0;
       q3,                    0,    P.L2, 0;
       -(q2 + q3) + P.phi4,   P.d4, P.a4, 0 ];
end
