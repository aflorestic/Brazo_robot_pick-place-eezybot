function A = eezy_matriz_dh(theta, d, a, alpha)
%EEZY_MATRIZ_DH  Matriz homogenea de Denavit-Hartenberg estandar.
%   A = Rot_z(theta) * Tras_z(d) * Tras_x(a) * Rot_x(alpha)
ct = cos(theta); st = sin(theta); ca = cos(alpha); sa = sin(alpha);
A = [ ct, -st*ca,  st*sa, a*ct;
      st,  ct*ca, -ct*sa, a*st;
      0,   sa,     ca,    d;
      0,   0,      0,     1 ];
end
