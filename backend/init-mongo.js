db = db.getSiblingDB('satac_analytics');

// Create the admin user in the satac_analytics database
db.createUser({
  user: 'admin',
  pwd: 'password',
  roles: [
    {
      role: 'readWrite',
      db: 'satac_analytics'
    }
  ]
});

print('User admin created in satac_analytics database');